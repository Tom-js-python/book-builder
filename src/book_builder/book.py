from pathlib import Path

from book_builder.manuscript import load_manuscript
from book_builder.metadata import load_metadata
from book_builder.models import Book


def load_book(book_dir: Path) -> Book:
    """Load and validate a book from its project directory."""
    metadata = load_metadata(book_dir / "metadata" / "metadata.txt")

    manuscript = load_manuscript(book_dir / "manuscript" / "story.txt")

    return Book(
        metadata=metadata,
        manuscript=manuscript,
    )
