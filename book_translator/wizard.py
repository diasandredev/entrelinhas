import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from rich.console import Console
from rich.panel import Panel
from rich.prompt import IntPrompt, Prompt
from rich.table import Table

console = Console()

COMMON_LANGUAGES = [
    ("English", "English"),
    ("Portuguese (Brazil)", "Portuguese (Brazil)"),
    ("Spanish", "Spanish"),
    ("German", "German"),
    ("French", "French"),
    ("Italian", "Italian"),
]


def scan_books_raw(raw_dir: str = "books/raw") -> List[Dict[str, Path]]:
    """
    Scans the books/raw directory for subdirectories (slugs) containing .epub files.
    Returns a list of dictionaries with slug, path, and filename.
    """
    base_path = Path(raw_dir).resolve()
    base_path.mkdir(parents=True, exist_ok=True)

    books = []
    for item in sorted(base_path.iterdir()):
        if item.is_dir():
            epubs = list(item.glob("*.epub"))
            if epubs:
                books.append({
                    "slug": item.name,
                    "epub_path": epubs[0],
                    "filename": epubs[0].name,
                })
    return books


def select_book_interactive(books: List[Dict[str, Path]]) -> Dict[str, Path]:
    """Displays a table of available books for the user to select."""
    if not books:
        console.print(
            Panel(
                "[bold yellow]No books found in 'books/raw/'[/bold yellow]\n\n"
                "To add a book, create a subfolder in [cyan]books/raw/{{slug}}/[/cyan] and place your [cyan].epub[/cyan] file inside.\n"
                "Example: [italic]books/raw/iron-gold/iron-gold.epub[/italic]",
                title="Warning",
                border_style="yellow",
            )
        )
        raise SystemExit(1)

    table = Table(title="📚 Available Books in books/raw", show_header=True, header_style="bold cyan")
    table.add_column("#", style="dim", width=4, justify="center")
    table.add_column("Slug", style="bold green", min_width=20)
    table.add_column("EPUB File", style="dim")

    for idx, book in enumerate(books, start=1):
        table.add_row(str(idx), book["slug"], book["filename"])

    console.print()
    console.print(table)
    console.print()

    while True:
        try:
            choice = IntPrompt.ask(
                "[bold cyan]Select a book number[/bold cyan]",
                default=1,
            )
            if 1 <= choice <= len(books):
                selected = books[choice - 1]
                console.print(f"👉 Selected book: [bold green]{selected['slug']}[/bold green] ({selected['filename']})\n")
                return selected
            console.print(f"[red]Invalid selection. Please enter a number between 1 and {len(books)}.[/red]")
        except (ValueError, KeyboardInterrupt):
            raise SystemExit(0)


def select_language_interactive(prompt_title: str, default_idx: int = 1) -> str:
    """Interactive menu to choose a language or input a custom one."""
    console.print(f"[bold]{prompt_title}:[/bold]")
    for idx, (label, lang_name) in enumerate(COMMON_LANGUAGES, start=1):
        is_def = " [dim](Default)[/dim]" if idx == default_idx else ""
        console.print(f"  [cyan][{idx}][/cyan] {label}{is_def}")
    console.print(f"  [cyan][{len(COMMON_LANGUAGES) + 1}][/cyan] Other (type manually)")

    while True:
        ans = Prompt.ask(
            "[bold cyan]Select an option or type a language[/bold cyan]",
            default=str(default_idx),
        ).strip()

        if ans.isdigit():
            num = int(ans)
            if 1 <= num <= len(COMMON_LANGUAGES):
                chosen = COMMON_LANGUAGES[num - 1][1]
                console.print(f"👉 Selected language: [bold green]{chosen}[/bold green]\n")
                return chosen
            elif num == len(COMMON_LANGUAGES) + 1:
                custom = Prompt.ask("[bold cyan]Enter language name (e.g. Japanese, Russian, etc.)[/bold cyan]").strip()
                if custom:
                    console.print(f"👉 Selected language: [bold green]{custom}[/bold green]\n")
                    return custom
        else:
            console.print(f"👉 Selected language: [bold green]{ans}[/bold green]\n")
            return ans


def select_mode_interactive() -> str:
    """Menu to choose between Target-Only (Translated only) and Bilingual."""
    console.print("[bold]Translation Mode:[/bold]")
    console.print("  [cyan][1][/cyan] Target-Only [dim](Replaces original text with translation)[/dim] [dim](Default)[/dim]")
    console.print("  [cyan][2][/cyan] Bilingual [dim](Original paragraph + Translated paragraph)[/dim]")

    ans = Prompt.ask(
        "[bold cyan]Select translation mode[/bold cyan]",
        default="1",
    ).strip()

    if ans == "2" or ans.lower().startswith("bi"):
        console.print("👉 Selected mode: [bold green]Bilingual (bilingual)[/bold green]\n")
        return "bilingual"

    console.print("👉 Selected mode: [bold green]Target-Only (target-only)[/bold green]\n")
    return "target-only"


def select_extent_interactive(total_chapters: Optional[int] = None, estimated_pages: Optional[int] = None) -> Tuple[Optional[int], Optional[int]]:
    """
    Menu to choose translation extent:
    Returns: (max_chapters, max_pages)
    """
    console.print("[bold]Translation Extent:[/bold]")
    info_parts = []
    if total_chapters:
        info_parts.append(f"{total_chapters} chapters/sections")
    if estimated_pages:
        info_parts.append(f"~{estimated_pages} pages")
    extra_info = f" ({', '.join(info_parts)})" if info_parts else ""

    console.print(f"  [cyan][1][/cyan] Full Book{extra_info} [dim](Default)[/dim]")
    console.print("  [cyan][2][/cyan] By Number of Chapters [dim](e.g., 1, 2, 5 chapters)[/dim]")
    console.print("  [cyan][3][/cyan] By Estimated Pages [dim](e.g., 5, 10, 20 pages - ~250 words/page)[/dim]")

    ans = Prompt.ask(
        "[bold cyan]Select an option[/bold cyan]",
        default="1",
    ).strip()

    if ans == "2":
        while True:
            num_str = Prompt.ask(
                "[bold cyan]How many chapters do you want to translate?[/bold cyan]",
                default="1",
            ).strip()
            if num_str.isdigit() and int(num_str) > 0:
                count = int(num_str)
                console.print(f"👉 Translating the first [bold green]{count}[/bold green] chapters.\n")
                return count, None
            console.print("[red]Please enter a positive integer greater than zero.[/red]")

    elif ans == "3":
        while True:
            num_str = Prompt.ask(
                "[bold cyan]How many estimated pages do you want to translate?[/bold cyan]",
                default="5",
            ).strip()
            if num_str.isdigit() and int(num_str) > 0:
                count = int(num_str)
                console.print(f"👉 Translating the first [bold green]{count}[/bold green] pages (~{count * 250} words).\n")
                return None, count
            console.print("[red]Please enter a positive integer greater than zero.[/red]")

    console.print("👉 Translating the [bold green]full book[/bold green].\n")
    return None, None


def check_cache_interactive(cached_count: int) -> bool:
    """
    Prompts the user to continue with cached translations or reset the cache.
    Returns True if the user wants to reset the cache.
    """
    if cached_count <= 0:
        return False

    console.print(
        Panel(
            f"[bold green]📦 Cached Progress Found![/bold green]\n\n"
            f"Detected [bold cyan]{cached_count}[/bold cyan] previously translated paragraphs in cache for this book.\n\n"
            f"  [cyan][1][/cyan] Resume where you left off [dim](Use existing cache)[/dim] [dim](Default)[/dim]\n"
            f"  [cyan][2][/cyan] Reset / Clear cache [dim](Translate from scratch)[/dim]",
            title="Book Cache",
            border_style="green",
        )
    )

    ans = Prompt.ask(
        "[bold cyan]Choose an option[/bold cyan]",
        default="1",
    ).strip()

    if ans == "2":
        console.print("👉 [bold yellow]Cache will be reset for this book. Translation will start from scratch.[/bold yellow]\n")
        return True

    console.print("👉 [bold green]Continuing with existing cache.[/bold green]\n")
    return False


def select_concurrency_interactive(speed_tok_s: float) -> int:
    """Menu to choose concurrency level based on model speed."""
    console.print("[bold]Parallel Processing Mode:[/bold]")
    if speed_tok_s > 0:
        console.print(f"  [dim]⚡ Calibrated Ollama speed: [bold green]{speed_tok_s} tok/s[/bold green][/dim]")
    console.print("  [cyan][1][/cyan] Turbo Parallel [dim](2 concurrent chapters)[/dim] [dim](Recommended)[/dim]")
    console.print("  [cyan][2][/cyan] Maximum Concurrency [dim](3 to 4 concurrent chapters)[/dim]")
    console.print("  [cyan][3][/cyan] Single Worker [dim](1 chapter at a time / sequential)[/dim]")

    ans = Prompt.ask(
        "[bold cyan]Choose concurrency level[/bold cyan]",
        default="1",
    ).strip()

    if ans == "2":
        console.print("👉 Processing with [bold green]3 concurrent workers[/bold green].\n")
        return 3
    elif ans == "3":
        console.print("👉 Processing [bold green]sequentially (1 worker)[/bold green].\n")
        return 1

    console.print("👉 Processing [bold green]Turbo (2 concurrent workers)[/bold green].\n")
    return 2


def run_wizard() -> Tuple[Path, str, str, str, Optional[int], Optional[int], bool, int, float, str, Path]:
    """
    Runs the full interactive wizard in English.
    Returns: (epub_path, source_lang, target_lang, mode, max_chapters, max_pages, reset_cache, workers, speed_tok_s, slug, output_path)
    """
    console.print(
        Panel.fit(
            "[bold cyan]📚 Book Translator - Interactive Setup[/bold cyan]\n"
            "[dim]Automated EPUB translation with local Ollama (translategemma:latest)[/dim]",
            border_style="cyan",
        )
    )

    books = scan_books_raw("books/raw")
    selected_book = select_book_interactive(books)
    slug = selected_book["slug"]

    # Speed benchmark calibration
    speed_tok_s = 0.0
    try:
        from .ollama_client import OllamaClient
        client = OllamaClient()
        if client.check_connection():
            with console.status("[yellow]⚡ Calibrating Ollama speed (translategemma:latest)...[/yellow]"):
                speed_tok_s = client.benchmark()
    except Exception:
        pass

    # Identify chapters, estimated pages, and hashes for cache inspection
    total_chapters = None
    estimated_pages = None
    book_hashes = []
    try:
        from bs4 import BeautifulSoup
        from .epub_parser import EPUBProcessor
        from .cache import TranslationCache
        processor = EPUBProcessor(str(selected_book["epub_path"]))
        doc_items = processor.get_document_items()
        total_chapters = len(doc_items)
        total_words = 0
        for it in doc_items:
            soup = BeautifulSoup(it.get_content().decode("utf-8", errors="replace"), "html.parser")
            for elem in processor.get_translatable_elements(soup):
                inner_html = processor.get_inner_html(elem)
                total_words += len(elem.get_text().split())
                if inner_html:
                    book_hashes.append(inner_html)
        estimated_pages = max(1, round(total_words / 250))
    except Exception:
        pass

    source_lang = select_language_interactive("What is the SOURCE language of the book?", default_idx=1)  # English default
    target_lang = select_language_interactive("What is the TARGET language for translation?", default_idx=2)   # PT-BR default
    mode = select_mode_interactive()
    max_chapters, max_pages = select_extent_interactive(total_chapters=total_chapters, estimated_pages=estimated_pages)
    workers = select_concurrency_interactive(speed_tok_s=speed_tok_s)

    # Check for existing cache
    reset_cache = False
    try:
        from .cache import TranslationCache
        cache = TranslationCache(".translation_cache.db")
        hashes = [TranslationCache.compute_hash(h, target_lang, "translategemma:latest") for h in book_hashes]
        cached_count = cache.count_matching_hashes(hashes)
        reset_cache = check_cache_interactive(cached_count)
    except Exception:
        pass

    # Destination directory: books/results/{{slug}}/
    results_dir = Path("books/results") / slug
    results_dir.mkdir(parents=True, exist_ok=True)

    suffix = "_bilingual" if mode == "bilingual" else "_translated"
    if max_chapters:
        suffix += f"_{max_chapters}caps"
    elif max_pages:
        suffix += f"_{max_pages}pags"

    out_filename = f"{selected_book['epub_path'].stem}{suffix}.epub"
    output_path = results_dir / out_filename

    return selected_book["epub_path"], source_lang, target_lang, mode, max_chapters, max_pages, reset_cache, workers, speed_tok_s, slug, output_path
