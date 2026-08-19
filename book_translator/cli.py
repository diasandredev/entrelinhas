import argparse
import logging
import sys
import time
from pathlib import Path
from rich.console import Console
from rich.logging import RichHandler
from rich.panel import Panel
from rich.progress import BarColumn, MofNCompleteColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn, TimeRemainingColumn
from rich.table import Table

from .core import BookTranslator
from .ollama_client import OllamaClient

console = Console()


def setup_logging(verbose: bool = False):
    """Configures formatted console logging using Rich."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(console=console, rich_tracebacks=True, show_path=False)],
    )


def create_parser() -> argparse.ArgumentParser:
    """Creates the command line argument parser."""
    parser = argparse.ArgumentParser(
        prog="book-translator",
        description="📚 Context-aware EPUB book translator powered by Ollama and translategemma",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "epub_path",
        nargs="?",
        default=None,
        help="Path or slug of the input EPUB file (if omitted, starts interactive wizard)",
    )
    parser.add_argument(
        "-t",
        "--target-lang",
        type=str,
        default="Portuguese (Brazil)",
        help="Target language for translation (e.g. 'Portuguese (Brazil)', 'Spanish', 'French')",
    )
    parser.add_argument(
        "-s",
        "--source-lang",
        type=str,
        default="English",
        help="Source language of the book (or 'auto' for automatic detection)",
    )
    parser.add_argument(
        "-m",
        "--model",
        type=str,
        default="translategemma:latest",
        help="Ollama model name to use",
    )
    parser.add_argument(
        "--ollama-url",
        type=str,
        default="http://localhost:11434",
        help="Local Ollama server API URL",
    )
    parser.add_argument(
        "--mode",
        choices=["bilingual", "target-only"],
        default="target-only",
        help="Translation mode: 'bilingual' (original + translation) or 'target-only' (translated only)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=str,
        default=None,
        help="Custom output EPUB file path",
    )
    parser.add_argument(
        "-c",
        "--max-chapters",
        type=int,
        default=None,
        help="Maximum number of chapters/sections to translate (optional)",
    )
    parser.add_argument(
        "-p",
        "--max-pages",
        type=int,
        default=None,
        help="Estimated maximum pages to translate (~250 words/page, optional)",
    )
    parser.add_argument(
        "-w",
        "--workers",
        type=int,
        default=2,
        help="Number of concurrent chapters translated in parallel (default: 2)",
    )
    parser.add_argument(
        "--context-size",
        type=int,
        default=3,
        help="Number of preceding paragraphs used as context to maintain narrative coherence",
    )
    parser.add_argument(
        "--style",
        type=str,
        default=None,
        help="Custom style/tone instruction (e.g. 'Poetic literary', 'Formal technical')",
    )
    parser.add_argument(
        "--cache-file",
        type=str,
        default=".translation_cache.db",
        help="Path to the SQLite cache database file",
    )
    parser.add_argument(
        "--reset-cache",
        action="store_true",
        default=False,
        help="Clears the cache for this book before starting (translates from scratch)",
    )
    return parser


def main():
    parser = create_parser()
    args = parser.parse_args()

    slug = None
    calibrated_speed = 0.0

    # If no argument was provided, launch interactive wizard
    if args.epub_path is None:
        from .wizard import run_wizard
        epub_file, source_lang, target_lang, mode, max_chapters, max_pages, reset_cache, wizard_workers, speed_tok_s, wizard_slug, output_path = run_wizard()
        args.target_lang = target_lang
        args.source_lang = source_lang
        args.mode = mode
        args.max_chapters = max_chapters
        args.max_pages = max_pages
        args.reset_cache = reset_cache or args.reset_cache
        args.workers = wizard_workers
        args.output = str(output_path)
        slug = wizard_slug
        calibrated_speed = speed_tok_s
    else:
        epub_file = Path(args.epub_path)
        # If user passed a slug (e.g. iron-gold) or relative path in books/raw
        if not epub_file.exists():
            candidate_raw = Path("books/raw") / args.epub_path
            if candidate_raw.is_dir():
                epubs = list(candidate_raw.glob("*.epub"))
                if epubs:
                    epub_file = epubs[0]
                    slug = candidate_raw.name
            elif candidate_raw.with_suffix(".epub").exists():
                epub_file = candidate_raw.with_suffix(".epub")
                slug = candidate_raw.stem

        if not epub_file.exists() or not epub_file.is_file():
            console.print(f"[bold red]Error:[/bold red] File or slug '{args.epub_path}' not found.", style="red")
            sys.exit(1)

        # If no output path was specified, place into books/results/{{slug}}/
        if not args.output:
            try:
                raw_parent = epub_file.resolve().parent
                if raw_parent.parent.name == "raw":
                    slug = raw_parent.name
                    results_dir = Path("books/results") / slug
                    results_dir.mkdir(parents=True, exist_ok=True)
                    suffix = "_bilingual" if args.mode == "bilingual" else "_translated"
                    if args.max_chapters:
                        suffix += f"_{args.max_chapters}caps"
                    elif args.max_pages:
                        suffix += f"_{args.max_pages}pags"
                    args.output = str(results_dir / f"{epub_file.stem}{suffix}.epub")
            except Exception:
                pass

    console.print(
        Panel.fit(
            f"[bold cyan]📚 Book Translator[/bold cyan] [dim](v0.1.0)[/dim]\n"
            f"[dim]Context-aware EPUB translator powered by Ollama & translategemma[/dim]",
            border_style="cyan",
        )
    )

    # 1. Connection check with Ollama
    client = OllamaClient(base_url=args.ollama_url, model=args.model)
    with console.status("[yellow]Checking Ollama connection...[/yellow]"):
        if not client.check_connection():
            console.print(
                f"[bold red]Error:[/bold red] Could not connect to Ollama at [underline]{args.ollama_url}[/underline].\n"
                f"Please make sure Ollama is running (`ollama serve`).",
                style="red",
            )
            sys.exit(1)

        available_models = client.list_models()
        model_found = any(args.model in m or m.startswith(args.model) for m in available_models)
        if not model_found:
            console.print(
                f"[bold yellow]Warning:[/bold yellow] Model '{args.model}' was not found in Ollama's model list.\n"
                f"Available models: {', '.join(available_models) if available_models else 'None'}\n"
                f"Attempting to proceed anyway...",
                style="yellow",
            )

    # 2. Initialize Concurrent Translator
    translator = BookTranslator(
        epub_path=str(epub_file),
        target_lang=args.target_lang,
        source_lang=args.source_lang,
        model=args.model,
        ollama_url=args.ollama_url,
        mode=args.mode,
        context_size=args.context_size,
        custom_style=args.style,
        cache_path=args.cache_file,
        max_chapters=args.max_chapters,
        max_pages=args.max_pages,
        slug=slug,
        reset_cache=args.reset_cache,
        workers=args.workers,
    )

    # Execution Information Table
    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_row("[bold]Input File:[/bold]", str(epub_file.name))
    table.add_row("[bold]Target Language:[/bold]", f"[green]{args.target_lang}[/green]")
    table.add_row("[bold]Source Language:[/bold]", args.source_lang)
    table.add_row("[bold]Ollama Model:[/bold]", f"[magenta]{args.model}[/magenta]")
    table.add_row("[bold]Mode:[/bold]", f"[blue]{args.mode}[/blue]")
    table.add_row(
        "[bold]Parallel Workers:[/bold]",
        f"[bold cyan]{args.workers} concurrent workers[/bold cyan]" if args.workers > 1 else "[dim]Sequential (1 worker)[/dim]",
    )
    if calibrated_speed > 0:
        table.add_row("[bold]Model Speed:[/bold]", f"[bold green]⚡ {calibrated_speed} tok/s[/bold green]")
    
    if args.max_chapters:
        extent_str = f"[yellow]{args.max_chapters} chapters[/yellow]"
    elif args.max_pages:
        extent_str = f"[yellow]~{args.max_pages} pages (~{args.max_pages * 250} words)[/yellow]"
    else:
        extent_str = "[green]Full book[/green]"
    table.add_row("[bold]Translation Extent:[/bold]", extent_str)
    table.add_row("[bold]Context Window:[/bold]", f"{args.context_size} paragraphs")
    table.add_row("[bold]Cached Items:[/bold]", str(translator.cache.count()))
    console.print(table)
    console.print()

    # 3. Execution with Interactive Progress Bar
    start_time = time.time()

    progress = Progress(
        SpinnerColumn(),
        TextColumn("[bold blue]{task.description}"),
        BarColumn(bar_width=35),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
        TimeRemainingColumn(),
        console=console,
    )

    try:
        with progress:
            manifest = translator.get_planned_manifest()
            total_chapters = len(manifest)

            chap_task = progress.add_task("[cyan]Chapters Completed", total=total_chapters)
            status_task = progress.add_task("[green]Progress", total=100)

            def on_progress(chap_idx, total_chaps, chap_name, curr_el, total_el, current_speed):
                speed_txt = f" (⚡ {current_speed} tok/s)" if current_speed > 0 else ""
                completed = translator.stats["completed_chapters"]
                progress.update(chap_task, completed=completed, description=f"[cyan]Chapters ({completed}/{total_chaps}){speed_txt}")
                progress.update(status_task, completed=curr_el, total=max(total_el, 1), description=f"[green]{chap_name[:25]}")

            output_file = translator.translate(
                output_path=args.output,
                progress_callback=on_progress,
            )
            progress.update(chap_task, completed=total_chapters, description="[cyan]Complete!")

        elapsed = time.time() - start_time
        console.print()
        console.print(
            Panel(
                f"[bold green]✨ Translation completed successfully![/bold green]\n\n"
                f"[bold]Output file:[/bold] [cyan]{output_file}[/cyan]\n"
                f"[bold]Total blocks translated:[/bold] {translator.stats['translated_elements']}\n"
                f"[bold]Cache hits:[/bold] {translator.stats['cache_hits']}\n"
                f"[bold]Ollama API calls:[/bold] {translator.stats['api_calls']}\n"
                f"[bold]Time elapsed:[/bold] {elapsed:.1f}s",
                title="Summary",
                border_style="green",
            )
        )
    except KeyboardInterrupt:
        console.print("\n[yellow]Translation interrupted by user. Progress saved in cache.[/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"\n[bold red]Fatal error during translation:[/bold red] {e}", style="red")
        sys.exit(1)


if __name__ == "__main__":
    main()
