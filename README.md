# 📚 Book Translator

A context-aware EPUB book translator designed for simplicity, consistency, and literary quality, powered by local **Ollama** and the **`translategemma:latest`** model.

---

## ⚡ Key Features

- **Smart Chapter Parallelization**: Translates multiple chapters concurrently (`--workers 2` to `4`), drastically reducing translation time.
- **Real-Time Speed Benchmark**: Automatically calibrates and displays generation speed in tokens per second (e.g. `⚡ 52.9 tok/s`).
- **Chapter-Isolated Sliding Context**: Each chapter maintains its own narrative context window, preserving character pronouns, tone, and terminology without cross-chapter contamination.
- **Interactive Wizard**: Simply run `python translate.py` to interactively select your book, languages, translation mode, extent, concurrency level, and cache preferences.
- **Flexible Extent Controls**:
  - 📖 **Full Book**
  - 📑 **By Number of Chapters** (e.g., first 2 or 5 chapters)
  - 📄 **By Estimated Pages** (e.g., first 5 or 10 pages for a quick preview, ~250 words/page)
- **Automatic Virtual Environment Detection**: No need to run `source .venv/bin/activate` every time; `translate.py` seamlessly detects and executes within the virtual environment.
- **Structured Project Layout**:
  - `books/raw/{{slug}}/*.epub` → Original raw EPUB files.
  - `books/results/{{slug}}/*_translated.epub` → Resulting translated EPUB files.
- **Thread-Safe SQLite Cache (WAL Mode)**: Safe concurrent reads and writes, allowing you to pause (`Ctrl+C`) and resume anytime without redundant API calls.
- **Media & Typography Preservation**: Retains all original cover art, illustrations, maps, drop caps, small caps, CSS hierarchy, and navigation table of contents links.

---

## 🚀 Getting Started

### 1. Place your EPUB in the input folder
Create a subfolder matching your book's slug inside `books/raw/` and place your `.epub` file there:
```
books/
└── raw/
    └── iron-gold/
        └── iron-gold.epub
```

### 2. Run the Translator (Interactive Wizard)
Run the script in your terminal:
```bash
python translate.py
```
The wizard will:
1. List available books in `books/raw/` for numbered selection.
2. Calibrate Ollama's local generation speed (tokens/second).
3. Ask for the source language (English, Spanish, Portuguese, German, French, etc.).
4. Ask for the target language (Portuguese (Brazil), Spanish, English, etc.).
5. Ask for the translation mode (Target-Only or Bilingual).
6. Ask for the translation extent (Full Book, Chapters, or Estimated Pages).
7. Ask for the concurrency level (Turbo 2 workers, Maximum 3-4 workers, or Sequential).
8. Prompt to **Resume** or **Reset** if existing cache is found.
9. Generate the translated book in `books/results/{{slug}}/`.

---

## 💻 Direct Command Line Usage (CLI)

You can also pass arguments directly without the interactive wizard:

```bash
# Turbo mode (2 concurrent workers) with target-only translation:
python translate.py iron-gold -w 2 --mode target-only

# Translate 5 estimated pages in bilingual mode:
python translate.py iron-gold -p 5 -w 2 --mode bilingual

# Translate the first 3 chapters:
python translate.py iron-gold -c 3 --mode target-only

# Reset cache and translate from scratch:
python translate.py iron-gold --reset-cache --mode target-only
```

---

## 🛠️ CLI Options Reference

| Option | Shorthand | Default | Description |
|---|---|---|---|
| `epub_path` | - | *optional* | Book slug or path to `.epub` file (opens Wizard if omitted) |
| `--workers` | `-w` | `2` | Number of concurrent chapter workers running in parallel |
| `--max-pages` | `-p` | `None` | Limit translation to estimated number of pages (~250 words/page) |
| `--max-chapters` | `-c` | `None` | Limit translation to a maximum number of chapters |
| `--reset-cache` | - | `False` | Clears cache for this book before starting (translates from scratch) |
| `--target-lang` | `-t` | `"Portuguese (Brazil)"` | Target language for translation |
| `--source-lang` | `-s` | `"English"` | Source language of the book (or `"auto"`) |
| `--model` | `-m` | `"translategemma:latest"` | Ollama model name |
| `--mode` | - | `"target-only"` | Translation mode: `target-only` or `bilingual` |
| `--context-size` | - | `3` | Number of preceding paragraphs in the sliding context window |
| `--output` | `-o` | Auto-generated | Custom output file path |
| `--style` | - | `None` | Custom tone/style instruction for the translation |
| `--cache-file` | - | `.translation_cache.db` | Path to the SQLite cache database file |

---

## 🧪 Running Tests

To run the automated integration test suite:
```bash
python tests/test_translator.py
```
