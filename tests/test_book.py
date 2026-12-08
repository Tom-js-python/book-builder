from pathlib import Path

import pytest
from pydantic import ValidationError

from book_builder.book import load_book
from book_builder.models import Book


@pytest.fixture
def book_dir(tmp_path):
    fixtures_dir = Path(__file__).parent / "fixtures"

    metadata_text = (fixtures_dir / "metadata.txt").read_text(encoding="utf-8")

    manuscript_text = (fixtures_dir / "story.txt").read_text(encoding="utf-8")

    metadata_text = metadata_text.replace(
        "Story Page Count: 20",
        "Story Page Count: 3",
    )

    metadata_dir = tmp_path / "metadata"
    manuscript_dir = tmp_path / "manuscript"

    metadata_dir.mkdir()
    manuscript_dir.mkdir()

    (metadata_dir / "metadata.txt").write_text(
        metadata_text,
        encoding="utf-8",
    )

    (manuscript_dir / "story.txt").write_text(
        manuscript_text,
        encoding="utf-8",
    )

    return tmp_path


def test_load_book(book_dir):
    book = load_book(book_dir)

    assert isinstance(book, Book)
    assert book.metadata.main_title == "The Enchanted Forest"
    assert book.manuscript.title == "The Enchanted Forest"
    assert book.manuscript.page_count == 3


def test_mismatched_titles(book_dir):
    path = book_dir / "manuscript" / "story.txt"

    text = path.read_text(encoding="utf-8")
    text = text.replace(
        "The Enchanted Forest",
        "A Different Story",
        1,
    )
    path.write_text(text, encoding="utf-8")

    with pytest.raises(
        ValidationError,
        match="Metadata and manuscript titles do not match",
    ):
        load_book(book_dir)


def test_mismatched_page_counts(book_dir):
    path = book_dir / "metadata" / "metadata.txt"

    text = path.read_text(encoding="utf-8")
    text = text.replace(
        "Story Page Count: 3",
        "Story Page Count: 4",
    )
    path.write_text(text, encoding="utf-8")

    with pytest.raises(
        ValidationError,
        match="Metadata and manuscript story page counts do not match",
    ):
        load_book(book_dir)


def test_missing_metadata_file(book_dir):
    (book_dir / "metadata" / "metadata.txt").unlink()

    with pytest.raises(FileNotFoundError):
        load_book(book_dir)


def test_missing_manuscript_file(book_dir):
    (book_dir / "manuscript" / "story.txt").unlink()

    with pytest.raises(FileNotFoundError):
        load_book(book_dir)


def test_load_book_without_supporting_content(book_dir):
    book = load_book(book_dir)

    assert book.frontmatter == {}
    assert book.backmatter == {}


def test_load_book_with_supporting_content(book_dir):
    frontmatter_dir = book_dir / "frontmatter"
    backmatter_dir = book_dir / "backmatter"

    frontmatter_dir.mkdir()
    backmatter_dir.mkdir()

    (frontmatter_dir / "copyright.txt").write_text(
        "# ${main_title}\n\nCreated by ${author}",
        encoding="utf-8",
    )

    (backmatter_dir / "AboutTheAuthor.txt").write_text(
        "# About the Author\n\nWritten by ${author}.",
        encoding="utf-8",
    )

    book = load_book(book_dir)

    assert set(book.frontmatter) == {"copyright"}
    assert set(book.backmatter) == {"AboutTheAuthor"}

    assert book.frontmatter["copyright"].heading == ("The Enchanted Forest")

    assert book.frontmatter["copyright"].paragraphs == [
        "Created by Example Author",
    ]

    assert book.backmatter["AboutTheAuthor"].paragraphs == [
        "Written by Example Author.",
    ]
