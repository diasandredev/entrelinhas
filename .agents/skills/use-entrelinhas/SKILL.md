---
name: use-entrelinhas
description: Run Entrelinhas non-interactively to translate EPUB books locally using Ollama and translategemma. Use whenever asked to translate an EPUB, list or preview books in books/raw, generate bilingual or target-only editions, resume a cached translation, or verify Entrelinhas runs.
---

# Using Entrelinhas (Agent Workflow)

Entrelinhas translates EPUB books locally via Ollama while preserving narrative context, typography, illustrations, drop caps, and TOC links.

> **Important for agents:** Never run bare `python entrelinhas.py` without an argument. Omitting `epub_path` launches the interactive wizard and blocks on stdin. Always pass either a book **slug** from `books/raw/` or an explicit path to an `.epub` file.

---

## 1. Pre-flight Checks

Run these checks before starting a translation:

1. **Confirm Ollama is running and the model is available:**
   - Check `http://localhost:11434/api/tags` (or `ollama list`).
   - Default model: `translategemma:latest`.
   - If Ollama is unreachable, ask the user to start `ollama serve` (or start it if permitted). If the model is missing, run `ollama pull translategemma:latest`.

2. **Check available Python environment:**
   - On Linux/macOS, `python entrelinhas.py ...` automatically re-executes inside `.venv/bin/python` when present.
   - On Windows, `entrelinhas.py` only checks `.venv/bin/python`, so invoke `.venv\Scripts\python.exe entrelinhas.py ...` directly if a `.venv` exists (or ensure dependencies are installed in the active Python).
   - If `entrelinhas` is installed in editable mode (`pip install -e .`), `entrelinhas ...` works as an alias for `python entrelinhas.py ...`.

3. **Locate the input EPUB:**
   - If the user gives a slug (e.g., `iron-gold`), verify `books/raw/<slug>/*.epub` or `books/raw/<slug>.epub` exists.
   - If the user gives a path, verify the `.epub` file exists.
   - To discover books, list directories under `books/raw/`.

---

## 2. Standard Command Recipes

### Fast preview (recommended before a full-book run)
Translate roughly 5 pages (~250 words/page) to confirm quality, style, and speed:

```bash
python entrelinhas.py <slug> -p 5 -w 2 --mode target-only
```

### Translate the first N chapters
```bash
python entrelinhas.py <slug> -c 3 -w 2 --mode target-only
```

### Bilingual edition (original + translated paragraphs)
```bash
python entrelinhas.py <slug> -p 5 -w 2 --mode bilingual
```

### Full book translation
```bash
python entrelinhas.py <slug> -w 2 --mode target-only
```

### Custom languages, style, or explicit output path
```bash
python entrelinhas.py path/to/book.epub \
  -s "English" \
  -t "Portuguese (Brazil)" \
  --style "Literary, natural Brazilian Portuguese" \
  --mode target-only \
  -w 2 \
  -o books/results/my-book/my-book_translated.epub
```

### Reset cache (translate from scratch)
```bash
python entrelinhas.py <slug> --reset-cache -w 2 --mode target-only
```

---

## 3. CLI Reference

Exact options from `entrelinhas/cli.py`:

| Option | Shorthand | Default | Notes |
|---|---|---|---|
| `epub_path` | — | *optional* | Book slug in `books/raw/` or path to `.epub`. **Required for non-interactive runs.** |
| `--target-lang` | `-t` | `"Portuguese (Brazil)"` | Target language name. |
| `--source-lang` | `-s` | `"English"` | Source language name, or `"auto"`. |
| `--model` | `-m` | `"translategemma:latest"` | Ollama model name. |
| `--ollama-url` | — | `"http://localhost:11434"` | Local Ollama API base URL. |
| `--mode` | — | `"target-only"` | `target-only` or `bilingual`. |
| `--output` | `-o` | Auto-generated | Custom output `.epub` path. |
| `--max-chapters` | `-c` | `None` | Limit number of chapters/sections to translate. |
| `--max-pages` | `-p` | `None` | Estimated max pages (~250 words/page). |
| `--workers` | `-w` | `2` | Concurrent chapters translated in parallel (`1` = sequential, `2`–`4` typical). |
| `--context-size` | — | `3` | Preceding paragraphs kept per chapter sliding context window. |
| `--style` | — | `None` | Extra tone/style instruction passed to the prompt. |
| `--cache-file` | — | `.translation_cache.db` | SQLite cache database path (WAL mode, thread-safe). |
| `--reset-cache` | — | `False` | Clears cache entries for this book before starting. |

---

## 4. Output Path & Naming Rules

When `-o` / `--output` is omitted and the input lives inside `books/raw/<slug>/`, Entrelinhas automatically writes to:

```text
books/results/<slug>/<epub_stem><suffix>.epub
```

Suffix rules:
- Mode: `_translated` (`target-only`) or `_bilingual` (`bilingual`).
- Extent (appended if set): `_<N>caps` for `--max-chapters`, otherwise `_<N>pags` for `--max-pages`.

Example:
- `python entrelinhas.py iron-gold -p 5 --mode bilingual` -> `books/results/iron-gold/iron-gold_bilingual_5pags.epub`
- `python entrelinhas.py iron-gold --mode target-only` -> `books/results/iron-gold/iron-gold_translated.epub`

If the input is outside `books/raw/`, always pass `-o <path>` explicitly so the destination is predictable.

---

## 5. Cache, Long Runs & Interruption

- **Resumable by default:** Progress is saved continuously in `.translation_cache.db` (SQLite WAL mode). If a run is interrupted (`Ctrl+C` or killed cleanly), re-running the same command resumes from cache without redoing translated blocks.
- **When to use `--reset-cache`:** Only when the user explicitly asks to retranslate from scratch, or after changing `--style` / `--model` / `--target-lang` when old cached paragraphs must not be reused.
- **Concurrency:** Use `-w 2` by default. Lower to `-w 1` if Ollama runs out of VRAM or times out; raise to `-w 3` or `-w 4` only when the local GPU handles it comfortably.
- **Long full-book runs:** Run asynchronously in the background when expected to take more than a few seconds, and report the expected output path.

---

## 6. Verification & Tests

After a translation finishes:
1. Check exit code is `0` and the CLI summary reports the output path, translated blocks, cache hits, and API calls.
2. Confirm the output `.epub` file exists and is non-empty.
3. For code changes to Entrelinhas itself, run:

```bash
python tests/test_translator.py
```

Note: Live model integration tests are automatically skipped if Ollama is unreachable.
