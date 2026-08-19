import concurrent.futures
import logging
import threading
from pathlib import Path
from typing import Callable, Dict, List, Optional

from .cache import TranslationCache
from .context import ContextManager
from .epub_parser import EPUBProcessor
from .ollama_client import OllamaClient

logger = logging.getLogger(__name__)


class BookTranslator:
    """Concurrent orchestrator for the chapter-based EPUB book translation process."""

    def __init__(
        self,
        epub_path: str,
        target_lang: str = "Portuguese (Brazil)",
        source_lang: Optional[str] = "English",
        model: str = "translategemma:latest",
        ollama_url: str = "http://localhost:11434",
        mode: str = "target-only",
        context_size: int = 3,
        custom_style: Optional[str] = None,
        cache_path: str = ".translation_cache.db",
        temperature: float = 0.2,
        max_chapters: Optional[int] = None,
        max_pages: Optional[int] = None,
        slug: Optional[str] = None,
        reset_cache: bool = False,
        workers: int = 2,
    ):
        self.epub_path = Path(epub_path).resolve()
        self.target_lang = target_lang
        self.source_lang = source_lang
        self.model = model
        self.mode = mode
        self.context_size = context_size
        self.custom_style = custom_style
        self.max_chapters = max_chapters
        self.max_pages = max_pages
        self.max_words = max_pages * 250 if max_pages and max_pages > 0 else None
        self.words_translated = 0
        self.slug = slug
        self.workers = max(1, workers)

        # Threading lock for global statistics and word count limits
        self.stats_lock = threading.Lock()

        # Components
        self.cache = TranslationCache(cache_path)
        self.client = OllamaClient(
            base_url=ollama_url,
            model=model,
            temperature=temperature,
        )
        self.processor = EPUBProcessor(str(self.epub_path))

        # Reset cache for this book if requested
        if reset_cache:
            if self.slug:
                self.cache.clear_slug(self.slug)
            from bs4 import BeautifulSoup
            hashes_to_delete = []
            for item in self.processor.get_document_items():
                soup = BeautifulSoup(item.get_content().decode("utf-8", errors="replace"), "html.parser")
                for elem in self.processor.get_translatable_elements(soup):
                    inner_html = self.processor.get_inner_html(elem)
                    if inner_html:
                        h = self.cache.compute_hash(inner_html, self.target_lang, self.model)
                        hashes_to_delete.append(h)
            self.cache.delete_hashes(hashes_to_delete)

        # Execution statistics
        self.stats = {
            "total_elements": 0,
            "translated_elements": 0,
            "cache_hits": 0,
            "api_calls": 0,
            "completed_chapters": 0,
        }

    def _process_chapter(
        self,
        chapter_info: Dict,
        total_chapters: int,
        progress_callback: Optional[Callable[[int, int, str, int, int, float], None]] = None,
    ):
        """Processes an individual chapter while maintaining its own isolated sliding context window."""
        item = chapter_info["item"]
        item_idx = chapter_info["index"]
        item_name = chapter_info["name"]

        # Isolated context for this chapter (zero narrative leakage across chapters)
        chapter_context = ContextManager(max_size=self.context_size)

        def translate_fn(text: str) -> str:
            # 1. Check word limit
            with self.stats_lock:
                if self.max_words and self.words_translated >= self.max_words:
                    return text

            word_count = len(text.split())

            # 2. Check SQLite cache (thread-safe)
            cached = self.cache.get(text, self.target_lang, self.model)
            if cached:
                with self.stats_lock:
                    self.stats["cache_hits"] += 1
                    self.stats["translated_elements"] += 1
                    self.words_translated += word_count
                chapter_context.add(text, cached)
                return cached

            # 3. Retrieve narrative context (only for regular phrases/paragraphs > 5 words)
            context_paras = chapter_context.get_source_context() if word_count > 5 else None

            # 4. Request translation from Ollama
            translated = self.client.translate(
                text=text,
                target_lang=self.target_lang,
                source_lang=self.source_lang,
                context_paragraphs=context_paras,
                custom_style=self.custom_style,
            )

            # 5. Save to cache and update chapter context
            self.cache.set(text, self.target_lang, self.model, translated, slug=self.slug)
            chapter_context.add(text, translated)

            with self.stats_lock:
                self.stats["api_calls"] += 1
                self.stats["translated_elements"] += 1
                self.words_translated += word_count

            return translated

        def on_element(curr_el, total_el):
            if progress_callback:
                current_speed = self.client.get_average_speed()
                progress_callback(item_idx, total_chapters, item_name, curr_el, total_el, current_speed)

        self.processor.process_item(
            item=item,
            translate_fn=translate_fn,
            mode=self.mode,
            on_element_processed=on_element,
        )

        with self.stats_lock:
            self.stats["completed_chapters"] += 1

    def get_planned_manifest(self) -> List[Dict]:
        """
        Returns the exact list of chapters/sections to be translated,
        respecting chapter or word/page limits.
        """
        manifest = self.processor.get_chapter_manifest()
        if self.max_chapters and self.max_chapters > 0:
            return manifest[: self.max_chapters]
        elif self.max_words and self.max_words > 0:
            from bs4 import BeautifulSoup

            filtered = []
            accumulated = 0
            for chap in manifest:
                filtered.append(chap)
                soup = BeautifulSoup(
                    chap["item"].get_content().decode("utf-8", errors="replace"),
                    "html.parser",
                )
                for elem in self.processor.get_translatable_elements(soup):
                    accumulated += len(elem.get_text().split())
                if accumulated >= self.max_words:
                    break
            return filtered
        return manifest

    def translate(
        self,
        output_path: Optional[str] = None,
        progress_callback: Optional[Callable[[int, int, str, int, int, float], None]] = None,
    ) -> str:
        """
        Executes the EPUB translation using concurrent chapter processing.
        """
        if not output_path:
            suffix = "_bilingual" if self.mode == "bilingual" else f"_{self.target_lang.lower().replace(' ', '_')}"
            output_path = str(self.epub_path.parent / f"{self.epub_path.stem}{suffix}.epub")

        manifest = self.get_planned_manifest()
        total_chapters = len(manifest)

        # Concurrent execution with ThreadPoolExecutor
        if self.workers > 1 and total_chapters > 1:
            with concurrent.futures.ThreadPoolExecutor(max_workers=self.workers) as executor:
                futures = [
                    executor.submit(self._process_chapter, chap, total_chapters, progress_callback)
                    for chap in manifest
                ]
                concurrent.futures.wait(futures)
                for f in futures:
                    f.result()
        else:
            # Sequential execution for 1 worker
            for chap in manifest:
                with self.stats_lock:
                    if self.max_words and self.words_translated >= self.max_words:
                        break
                self._process_chapter(chap, total_chapters, progress_callback)

        # Save final translated EPUB file
        self.processor.save(output_path)
        return output_path
