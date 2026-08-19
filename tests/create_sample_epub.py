#!/usr/bin/env python3
"""
Generates a sample EPUB book for translation testing.
Usage:
    python tests/create_sample_epub.py [output_path.epub]
"""

import sys
from pathlib import Path
from ebooklib import epub


def generate_sample_book(output_path: str = "sample_book.epub"):
    book = epub.EpubBook()
    book.set_identifier("sample-book-demo-001")
    book.set_title("The Clockwork Dragon")
    book.set_language("en")
    book.add_author("Eleanor Vance")

    # Chapter 1
    c1 = epub.EpubHtml(title="Chapter 1: The Discovery", file_name="chap_01.xhtml", lang="en")
    c1.content = """
    <html>
      <head><title>Chapter 1: The Discovery</title></head>
      <body>
        <h1>Chapter 1: The Discovery</h1>
        <p>In the quiet attic of the ancient university, dust motes danced in the afternoon light.</p>
        <p>Professor Higgins pulled back the heavy canvas sheet, revealing an intricate metallic sculpture with <em>bronze scales</em> and sapphire eyes.</p>
        <p>"Remarkable," he murmured to himself. "The legends of the clockwork guardian were true after all."</p>
        <p>He carefully turned the silver key on its flank, waiting for the first gear to turn.</p>
      </body>
    </html>
    """

    # Chapter 2
    c2 = epub.EpubHtml(title="Chapter 2: Awakening", file_name="chap_02.xhtml", lang="en")
    c2.content = """
    <html>
      <head><title>Chapter 2: Awakening</title></head>
      <body>
        <h1>Chapter 2: Awakening</h1>
        <p>A soft mechanical hum resonated through the chamber.</p>
        <p>The dragon's eyes flickered with a warm azure glow, and its wings unfurled with <strong>unmatched precision</strong>.</p>
        <p>Clara stepped back in awe. She had never witnessed magic and engineering intertwined in such harmony.</p>
      </body>
    </html>
    """

    book.add_item(c1)
    book.add_item(c2)
    book.toc = (c1, c2)
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = ["nav", c1, c2]

    epub.write_epub(output_path, book, {})
    print(f"Sample book successfully created at: {output_path}")


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "sample_book.epub"
    generate_sample_book(out)
