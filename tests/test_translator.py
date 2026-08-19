import os
import sys
import shutil
import tempfile
from pathlib import Path

# Auto-reexecutes using the virtual environment (.venv) if available
CURRENT_DIR = Path(__file__).resolve().parent.parent
VENV_PYTHON = CURRENT_DIR / ".venv" / "bin" / "python"
if VENV_PYTHON.is_file() and sys.executable != str(VENV_PYTHON) and not os.environ.get("_TEST_TRANSLATOR_VENV"):
    os.environ["_TEST_TRANSLATOR_VENV"] = "1"
    os.execv(str(VENV_PYTHON), [str(VENV_PYTHON)] + sys.argv)

# Add root directory to sys.path
sys.path.insert(0, str(CURRENT_DIR))

import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup

from book_translator.cache import TranslationCache
from book_translator.context import ContextManager
from book_translator.core import BookTranslator
from book_translator.epub_parser import EPUBProcessor
from book_translator.ollama_client import OllamaClient


def create_sample_epub(output_path: str):
    """Creates a small sample EPUB with multiple chapters and formatted text for testing."""
    book = epub.EpubBook()
    book.set_identifier("sample-book-test-123")
    book.set_title("The Timekeeper's Apprentice")
    book.set_language("en")
    book.add_author("Arthur Pendelton")

    # Chapter 1
    c1 = epub.EpubHtml(title="Chapter 1: The Workshop", file_name="chap_01.xhtml", lang="en")
    c1.content = """
    <html>
      <head><title>Chapter 1</title></head>
      <body>
        <h1>Chapter 1: The Workshop</h1>
        <p>In the heart of the old city, Master Alden adjusted his <em>magnifying spectacles</em>.</p>
        <p>He carefully placed the golden gear inside the clockwork bird. "It must be ready by tomorrow," he whispered.</p>
        <p>His young apprentice, Clara, watched with <strong>wide, curious eyes</strong>.</p>
      </body>
    </html>
    """

    # Chapter 2
    c2 = epub.EpubHtml(title="Chapter 2: The Secret", file_name="chap_02.xhtml", lang="en")
    c2.content = """
    <html>
      <head><title>Chapter 2</title></head>
      <body>
        <h1>Chapter 2: The Secret</h1>
        <p>The dawn brought a gentle mist over the cobblestone streets.</p>
        <p>Clara picked up the bronze key from the workbench and unlocked the wooden chest.</p>
      </body>
    </html>
    """

    book.add_item(c1)
    book.add_item(c2)

    book.toc = (
        epub.Link("chap_01.xhtml", "Chapter 1: The Workshop", "intro"),
        epub.Link("chap_02.xhtml", "Chapter 2: The Secret", "chapter2"),
    )

    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())

    book.spine = ["nav", c1, c2]

    epub.write_epub(output_path, book, {})
    print(f"Sample EPUB created at: {output_path}")


def run_integration_tests():
    temp_dir = tempfile.mkdtemp()
    try:
        sample_epub = os.path.join(temp_dir, "sample_book.epub")
        create_sample_epub(sample_epub)

        # 1. Test connection with Ollama
        client = OllamaClient()
        if not client.check_connection():
            print("⚠️ Ollama is not running on localhost:11434. Skipping live model tests.")
            return

        cache_db = os.path.join(temp_dir, "test_cache.db")

        # 2. Test Bilingual Translation
        print("\n--- Testing Bilingual translation with Ollama translategemma:latest ---")
        translator = BookTranslator(
            epub_path=sample_epub,
            target_lang="Portuguese (Brazil)",
            source_lang="English",
            model="translategemma:latest",
            mode="bilingual",
            cache_path=cache_db,
            context_size=2,
            workers=2,
        )

        bilingual_output = os.path.join(temp_dir, "sample_bilingual.epub")
        translator.translate(output_path=bilingual_output)

        assert os.path.exists(bilingual_output), "Bilingual output EPUB was not created!"
        print(f"Bilingual EPUB successfully generated: {bilingual_output}")
        print(f"Statistics: {translator.stats}")

        # Verify translated nodes in EPUB
        trans_book = epub.read_epub(bilingual_output)
        for item in trans_book.get_items():
            if item.get_type() == ebooklib.ITEM_DOCUMENT:
                soup = BeautifulSoup(item.get_content().decode("utf-8"), "html.parser")
                translated_nodes = soup.find_all(class_="translated-text")
                if translated_nodes:
                    print("\nExample translated bilingual node:")
                    for node in translated_nodes[:2]:
                        print(f" - {node}")

        # 3. Test Cache Hit on Second Run
        print("\n--- Testing cache retrieval ---")
        translator_cached = BookTranslator(
            epub_path=sample_epub,
            target_lang="Portuguese (Brazil)",
            source_lang="English",
            model="translategemma:latest",
            mode="bilingual",
            cache_path=cache_db,
            context_size=2,
            workers=2,
        )
        bilingual_output_2 = os.path.join(temp_dir, "sample_bilingual_2.epub")
        translator_cached.translate(output_path=bilingual_output_2)

        print(f"Statistics on 2nd run: {translator_cached.stats}")
        assert translator_cached.stats["cache_hits"] > 0, "Cache hits should be greater than zero!"
        assert translator_cached.stats["api_calls"] == 0, "No API calls should be made on cached run!"
        print("Cache worked perfectly (100% hits, 0 API calls)!")

        # 4. Test Target-Only Mode
        print("\n--- Testing target-only mode ---")
        target_only_output = os.path.join(temp_dir, "sample_target_only.epub")
        translator_target = BookTranslator(
            epub_path=sample_epub,
            target_lang="Portuguese (Brazil)",
            source_lang="English",
            model="translategemma:latest",
            mode="target-only",
            cache_path=cache_db,
            workers=2,
        )
        translator_target.translate(output_path=target_only_output)
        assert os.path.exists(target_only_output), "Target-only output EPUB was not created!"

        target_book = epub.read_epub(target_only_output)
        for item in target_book.get_items():
            if item.get_type() == ebooklib.ITEM_DOCUMENT:
                soup = BeautifulSoup(item.get_content().decode("utf-8"), "html.parser")
                p_texts = [p.get_text(strip=True) for p in soup.find_all("p")]
                print(f"Target-only paragraphs in document: {p_texts}")

        print("\n✅ All integration tests passed successfully!")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    run_integration_tests()
