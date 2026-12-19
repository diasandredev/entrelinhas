<p align="center">
  <img src="assets/entrelinhas-logo.png" alt="Entrelinhas logo" width="184" />
</p>

# Entrelinhas

Read between the lines. Context-aware literary EPUB translation that runs locally with Ollama.

Entrelinhas is a command-line tool for translating EPUB books while preserving narrative context, literary quality, and the original typography of the edition. It runs entirely on your machine with [Ollama](https://ollama.com) and the `translategemma:latest` model.

## Features

- **Parallel chapter translation**: translate multiple chapters concurrently with `--workers 2` to `4`.
- **Speed calibration**: automatically measures local generation speed in tokens per second.
- **Chapter-isolated sliding context**: each chapter keeps its own narrative context window, preserving character pronouns, tone, and terminology without cross-chapter contamination.
- **Interactive wizard**: run `python entrelinhas.py` to choose the book, languages, translation mode, extent, concurrency, and cache behavior.
- **Flexible extent controls**: translate the full book, the first N chapters, or an estimated number of pages (~250 words per page) for quick previews.
- **Bilingual or target-only output**: keep the original text alongside each translation, or produce a translated-only edition.
- **Resumable, thread-safe cache**: a SQLite cache in WAL mode lets you interrupt with `Ctrl+C` and resume later without repeating requests.
- **Typography and media preservation**: keeps cover art, illustrations, maps, drop caps, small caps, CSS hierarchy, and navigation/TOC links.
- **Automatic virtual environment detection**: `entrelinhas.py` re-executes itself inside `.venv` when present, so there is no need to activate it manually.

## Requirements

- Python 3.9+
- Ollama running locally (`ollama serve`)
- The `translategemma` model:

```bash
ollama pull translategemma:latest
```

## Installation

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Optionally, install the `entrelinhas` command in editable mode:

```bash
pip install -e .
entrelinhas --help
```

## Usage

### 1. Add an EPUB book

Create a folder named after the book's slug inside `books/raw/` and place the `.epub` file there:

```
books/
└── raw/
    └── iron-gold/
        └── iron-gold.epub
```

### 2. Run the translator

```bash
python entrelinhas.py
```

The interactive wizard will:

1. List the books in `books/raw/` for numbered selection.
2. Calibrate Ollama's local generation speed.
3. Ask for the source language (English, Spanish, Portuguese, German, French, etc.).
4. Ask for the target language (Portuguese (Brazil), Spanish, English, etc.).
5. Ask for the translation mode (target-only or bilingual).
6. Ask for the translation extent (full book, number of chapters, or estimated pages).
7. Ask for the concurrency level (Turbo with 2 workers, Maximum with 3-4 workers, or Sequential).
8. Offer to resume or reset the cache if a previous run is found.
9. Write the translated book to `books/results/{{slug}}/`.

### Direct CLI usage

The wizard can be bypassed by passing arguments directly. The `entrelinhas` command (when installed) accepts the same options as `python entrelinhas.py`:

```bash
# Two concurrent workers, target-only translation
python entrelinhas.py iron-gold -w 2 --mode target-only

# Translate an estimated 5 pages in bilingual mode
python entrelinhas.py iron-gold -p 5 -w 2 --mode bilingual

# Translate the first 3 chapters
python entrelinhas.py iron-gold -c 3 --mode target-only

# Ignore the cache and translate from scratch
python entrelinhas.py iron-gold --reset-cache --mode target-only
```

## CLI Reference

| Option | Shorthand | Default | Description |
|---|---|---|---|
| `epub_path` | - | *optional* | Book slug or path to an `.epub` file (starts the wizard if omitted) |
| `--target-lang` | `-t` | `"Portuguese (Brazil)"` | Target language for translation |
| `--source-lang` | `-s` | `"English"` | Source language of the book (or `"auto"`) |
| `--model` | `-m` | `"translategemma:latest"` | Ollama model name |
| `--ollama-url` | - | `"http://localhost:11434"` | Local Ollama server API URL |
| `--mode` | - | `"target-only"` | Translation mode: `target-only` or `bilingual` |
| `--output` | `-o` | Auto-generated | Custom output file path |
| `--max-chapters` | `-c` | `None` | Maximum number of chapters/sections to translate |
| `--max-pages` | `-p` | `None` | Estimated maximum number of pages to translate (~250 words/page) |
| `--workers` | `-w` | `2` | Number of chapters translated concurrently |
| `--context-size` | - | `3` | Number of preceding paragraphs kept in the sliding context window |
| `--style` | - | `None` | Custom tone/style instruction for the translation |
| `--cache-file` | - | `.translation_cache.db` | Path to the SQLite cache database |
| `--reset-cache` | - | `False` | Clear the cache for this book before starting |

## Output layout

Translated files are written to `books/results/{{slug}}/` using a suffix that reflects the run configuration:

```
books/
└── results/
    └── iron-gold/
        ├── iron-gold_translated.epub
        └── iron-gold_bilingual.epub
```

## Running tests

```bash
python tests/test_translator.py
```

The integration tests require a running Ollama instance with `translategemma:latest`; if Ollama is unreachable, the live model tests are skipped.
