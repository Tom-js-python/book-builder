from pathlib import Path

from book_builder.manuscript import load_manuscript
from book_builder.metadata import load_metadata
from book_builder.models import Book
from book_builder.supporting_content import (
    load_supporting_directory,
)


def load_book(book_dir: Path) -> Book:
    """Load and validate a book from its project directory."""
    metadata = load_metadata(book_dir / "metadata" / "metadata.txt")

    manuscript = load_manuscript(book_dir / "manuscript" / "story.txt")

    frontmatter = load_supporting_directory(
        book_dir / "frontmatter",
        metadata,
    )

    backmatter = load_supporting_directory(
        book_dir / "backmatter",
        metadata,
    )

    return Book(
        metadata=metadata,
        manuscript=manuscript,
        frontmatter=frontmatter,
        backmatter=backmatter,
    )
