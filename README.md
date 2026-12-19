<p align="center">
  <img src="assets/entrelinhas-logo.png" alt="Entrelinhas logo" width="184" />
</p>

<h1 align="center">Entrelinhas</h1>

<p align="center">
  <em>Read between the lines.</em> Context-aware literary EPUB translation running locally with Ollama.
</p>

<p align="center">
  <a href="#features">Features</a> &middot;
  <a href="#installation">Installation</a> &middot;
  <a href="#usage">Usage</a> &middot;
  <a href="#cli-reference">CLI Reference</a> &middot;
  <a href="#running-tests">Tests</a>
</p>

---

Entrelinhas is a command-line tool for translating EPUB books while preserving narrative context, literary tone, and the original typography of the edition. Everything runs locally on your machine using [Ollama](https://ollama.com) and `translategemma:latest`.

## Features

| Capability | Description |
|---|---|
| **Parallel chapter translation** | Translate multiple chapters concurrently with `--workers 2` to `4`. |
| **Speed calibration** | Automatically measures local generation speed in tokens per second. |
| **Chapter-isolated context** | Each chapter keeps its own sliding context window, preserving pronouns, tone, and terminology without cross-chapter contamination. |
| **Interactive wizard** | Run `python entrelinhas.py` to select the book, languages, mode, extent, concurrency, and cache behavior. |
| **Flexible extent controls** | Translate the full book, the first `N` chapters, or an estimated number of pages (~250 words per page) for quick previews. |
| **Bilingual or target-only output** | Produce a translated-only edition or keep the original text paired alongside each translated paragraph. |
| **Resumable SQLite cache** | Thread-safe WAL-mode cache lets you interrupt with `Ctrl+C` and resume later without repeating requests. |
| **Typography & media preservation** | Keeps cover art, illustrations, maps, drop caps, small caps, CSS hierarchy, and navigation/TOC links intact. |
| **Automatic `.venv` detection** | Re-executes inside `.venv` when present, so there is no need to activate it manually. |

## Requirements

- **Python** 3.9+
- **Ollama** running locally (`ollama serve`)
- The **`translategemma`** model:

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

```text
books/
└── raw/
    └── iron-gold/
        └── iron-gold.epub
```

### 2. Run the interactive wizard

```bash
python entrelinhas.py
```

The wizard guides you through:

1. Selecting a book from `books/raw/`
2. Calibrating Ollama's local generation speed
3. Choosing the source language (English, Spanish, Portuguese, German, French, etc.)
4. Choosing the target language (Portuguese (Brazil), Spanish, English, etc.)
5. Picking the translation mode (`target-only` or `bilingual`)
6. Setting the extent (full book, chapter count, or estimated pages)
7. Selecting concurrency (Turbo with 2 workers, Maximum with 3–4 workers, or Sequential)
8. Resuming or resetting the cache when a previous run exists
9. Writing the finished EPUB to `books/results/<slug>/`

### Direct CLI usage

Bypass the wizard by passing arguments directly. When installed in editable mode, `entrelinhas` accepts the exact same options as `python entrelinhas.py`:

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
| `epub_path` | — | *optional* | Book slug or path to an `.epub` file (launches the wizard if omitted) |
| `--target-lang` | `-t` | `"Portuguese (Brazil)"` | Target language for translation |
| `--source-lang` | `-s` | `"English"` | Source language of the book (or `"auto"`) |
| `--model` | `-m` | `"translategemma:latest"` | Ollama model name |
| `--ollama-url` | — | `"http://localhost:11434"` | Local Ollama server API URL |
| `--mode` | — | `"target-only"` | Translation mode: `target-only` or `bilingual` |
| `--output` | `-o` | Auto-generated | Custom output file path |
| `--max-chapters` | `-c` | `None` | Maximum number of chapters/sections to translate |
| `--max-pages` | `-p` | `None` | Estimated maximum number of pages to translate (~250 words/page) |
| `--workers` | `-w` | `2` | Number of chapters translated concurrently |
| `--context-size` | — | `3` | Number of preceding paragraphs kept in the sliding context window |
| `--style` | — | `None` | Custom tone/style instruction for the translation |
| `--cache-file` | — | `.translation_cache.db` | Path to the SQLite cache database |
| `--reset-cache` | — | `False` | Clear the cache for this book before starting |

## Output Layout

Translated files are written to `books/results/<slug>/` with a suffix reflecting the selected mode:

```text
books/
└── results/
    └── iron-gold/
        ├── iron-gold_translated.epub
        └── iron-gold_bilingual.epub
```

## Running Tests

```bash
python tests/test_translator.py
```

Integration tests require a running Ollama instance with `translategemma:latest`. If Ollama is unreachable, the live model tests are skipped automatically.
