import copy
import io
import logging
import re
from pathlib import Path
from typing import Callable, Iterator, List, Optional, Tuple
from bs4 import BeautifulSoup, NavigableString, Tag
import ebooklib
from ebooklib import epub

logger = logging.getLogger(__name__)

# Tags commonly containing translatable text blocks
TRANSLATABLE_TAGS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "li", "dd", "dt", "figcaption"}

# Elegant CSS injected in bilingual mode
BILINGUAL_CSS = """
/* Book Translator - Bilingual Style */
.translated-text {
    font-style: italic;
    opacity: 0.92;
    margin-top: 0.25em;
    margin-bottom: 0.75em;
    font-size: 0.98em;
    line-height: inherit;
}
"""


def clean_translated_html(raw_html: str, parent_tag: Tag) -> str:
    """
    Sanitizes translated HTML:
    1. Removes markdown fences (```html ... ```).
    2. Unwraps outer block tags (<p>, <h1>, <div>) to avoid invalid nested hierarchy.
    3. Strips extraneous outer quotes added by the model unless the original was quoted.
    4. Handles dropcaps and smallcaps to ensure authentic typography matching publisher design.
    """
    text = raw_html.strip()

    # 1. Remove markdown fences
    if text.startswith("```") and text.endswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1]).strip()

    # 2. Remove conversational prefixes
    text = re.sub(r"^(?:Here is the translation|Translation|Tradução|Aqui está a tradução):\s*", "", text, flags=re.IGNORECASE).strip()

    # 3. Unwrap outer duplicate block tags
    temp_soup = BeautifulSoup(text, "html.parser")
    valid_children = [c for c in temp_soup.contents if not (isinstance(c, str) and not c.strip())]
    if len(valid_children) == 1 and isinstance(valid_children[0], Tag):
        if valid_children[0].name in [parent_tag.name, "p", "div", "h1", "h2", "h3", "h4", "h5", "h6"]:
            text = "".join(str(c) for c in valid_children[0].contents).strip()

    # 4. Remove extraneous quotes if original was not quoted
    orig_text = parent_tag.get_text(strip=True)
    orig_has_quotes = False
    if len(orig_text) >= 2:
        orig_has_quotes = (orig_text[0] in ('"', '“', '«') and orig_text[-1] in ('"', '”', '»'))
    if not orig_has_quotes:
        if len(text) >= 2 and text[0] in ('"', '“', '«', "'") and text[-1] in ('"', '”', '»', "'"):
            text = text[1:-1].strip()

    # 5. Dropcaps and smallcaps handling
    classes = [str(c).lower() for c in parent_tag.get("class", [])]
    is_dropcap = any(any(k in c for k in ["dropcap", "first-letter", "initial"]) for c in classes)
    if is_dropcap:
        # Strip leading quotes or punctuation so CSS ::first-letter targets the alphabetical letter
        text = re.sub(r'^[“\"\'«\(\[\s\.,;:\-]+', '', text)

        # Reconstruct smallcaps / char-first structure if original had it
        orig_has_smallcaps = bool(parent_tag.find(class_=lambda c: c and any(k in str(c).lower() for k in ["smallcaps", "char-first"])))
        if orig_has_smallcaps and "<span" not in text:
            words = text.split()
            if len(words) > 0:
                first_word = words[0]
                first_letter = first_word[0].upper()
                rest_first_word = first_word[1:].upper()
                num_sc_words = min(len(words), 3)
                smallcaps_words = " ".join(words[1:num_sc_words]).upper()
                remaining = " ".join(words[num_sc_words:])
                if smallcaps_words:
                    sc_content = f"{rest_first_word} {smallcaps_words} "
                else:
                    sc_content = f"{rest_first_word} "
                if remaining:
                    text = f'{first_letter}<span class="char-first"><span class="smallcaps">{sc_content}</span></span>{remaining}'
                else:
                    text = f'{first_letter}<span class="char-first"><span class="smallcaps">{sc_content.strip()}</span></span>'

    return text


class EPUBProcessor:
    """Loads, inspects, translates nodes, and writes the EPUB file with strict structure preservation."""

    def __init__(self, epub_path: str):
        self.epub_path = Path(epub_path).resolve()
        if not self.epub_path.exists():
            raise FileNotFoundError(f"EPUB file not found: {self.epub_path}")
        self.book = epub.read_epub(str(self.epub_path), {"ignore_ncx": False})

    def get_document_items(self) -> List[epub.EpubItem]:
        """Returns all EPUB items that are HTML/XHTML documents in true spine reading order."""
        items = []
        spine_item_ids = [s[0] if isinstance(s, tuple) else s for s in self.book.spine]
        for s_id in spine_item_ids:
            item = self.book.get_item_with_id(s_id)
            if item and item.get_type() == ebooklib.ITEM_DOCUMENT and item not in items:
                items.append(item)

        # Fallback if spine is empty
        if not items:
            for item in self.book.get_items():
                if item.get_type() == ebooklib.ITEM_DOCUMENT:
                    items.append(item)
        return items

    def get_chapter_manifest(self) -> List[dict]:
        """
        Returns structured list of chapters/sections with human-friendly names,
        cross-referencing the spine with TOC and HTML heading tags.
        """
        toc_titles = {}

        def extract_toc(toc_list):
            for entry in toc_list:
                if isinstance(entry, (list, tuple)):
                    extract_toc(entry)
                elif isinstance(entry, epub.Link):
                    file_href = entry.href.split("#")[0]
                    if file_href not in toc_titles:
                        toc_titles[file_href] = entry.title
                elif hasattr(entry, "title") and hasattr(entry, "href"):
                    file_href = entry.href.split("#")[0]
                    if file_href not in toc_titles:
                        toc_titles[file_href] = entry.title

        try:
            if hasattr(self.book, "toc") and self.book.toc:
                extract_toc(self.book.toc)
        except Exception:
            pass

        manifest = []
        doc_items = self.get_document_items()
        for idx, item in enumerate(doc_items, start=1):
            file_name = item.get_name()
            # 1. Try TOC title
            title = toc_titles.get(file_name) or toc_titles.get(Path(file_name).name)

            # 2. Try HTML heading tag
            if not title:
                try:
                    soup = BeautifulSoup(item.get_content().decode("utf-8", errors="replace"), "html.parser")
                    h = soup.find(["h1", "h2", "title"])
                    if h and h.get_text(strip=True):
                        h_text = h.get_text(strip=True)
                        if len(h_text) < 60:
                            title = h_text
                except Exception:
                    pass

            # 3. Fallback
            if not title:
                title = f"Chapter {idx} ({Path(file_name).stem})"

            manifest.append({
                "index": idx,
                "item": item,
                "name": title,
                "file_name": file_name,
            })
        return manifest

    @staticmethod
    def get_translatable_elements(soup: BeautifulSoup) -> List[Tag]:
        """Extracts translatable elements from an HTML document while preserving semantic order."""
        elements: List[Tag] = []
        for tag in soup.find_all(TRANSLATABLE_TAGS):
            has_parent_translatable = any(
                parent.name in TRANSLATABLE_TAGS for parent in tag.parents if parent != soup
            )
            if has_parent_translatable:
                continue

            text_content = tag.get_text(strip=True)
            if not text_content or len(text_content) < 2:
                continue

            elements.append(tag)
        return elements

    @staticmethod
    def get_inner_html(tag: Tag) -> str:
        """Gets inner HTML content with inline tags preserved."""
        return "".join(str(c) for c in tag.contents).strip()

    def process_item(
        self,
        item: epub.EpubItem,
        translate_fn: Callable[[str], str],
        mode: str = "target-only",
        on_element_processed: Optional[Callable[[int, int], None]] = None,
    ):
        """
        Processes and translates the HTML content of an EPUB item with strict formatting preservation.
        """
        raw_content = item.get_content().decode("utf-8", errors="replace")
        soup = BeautifulSoup(raw_content, "html.parser")

        # Inject bilingual styling in head if in bilingual mode
        if mode == "bilingual":
            head = soup.find("head")
            if head:
                style_tag = soup.new_tag("style", type="text/css")
                style_tag.string = BILINGUAL_CSS
                head.append(style_tag)

        elements = self.get_translatable_elements(soup)
        total_elements = len(elements)

        for idx, elem in enumerate(elements, start=1):
            inner_html = self.get_inner_html(elem)
            if not inner_html:
                if on_element_processed:
                    on_element_processed(idx, total_elements)
                continue

            try:
                translated_raw = translate_fn(inner_html)
            except Exception as e:
                logger.error(f"Error translating element: {e}")
                translated_raw = inner_html  # fallback to original

            sanitized_html = clean_translated_html(translated_raw, elem)

            if mode == "bilingual":
                trans_elem = soup.new_tag(elem.name)
                existing_classes = elem.get("class", [])
                if isinstance(existing_classes, str):
                    existing_classes = [existing_classes]
                filtered_classes = [
                    c for c in existing_classes
                    if not any(k in str(c).lower() for k in ["dropcap", "first-letter", "initial"])
                ]
                trans_elem["class"] = filtered_classes + ["translated-text"]

                parsed_trans = BeautifulSoup(sanitized_html, "html.parser")
                for child in list(parsed_trans.contents):
                    trans_elem.append(child)

                elem.insert_after(trans_elem)
            else:
                elem.clear()
                parsed_trans = BeautifulSoup(sanitized_html, "html.parser")
                for child in list(parsed_trans.contents):
                    elem.append(child)

            if on_element_processed:
                on_element_processed(idx, total_elements)

        item.set_content(str(soup).encode("utf-8"))

    def save(self, output_path: str):
        """Saves modified EPUB book to output path."""
        out = Path(output_path).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        epub.write_epub(str(out), self.book, {})
