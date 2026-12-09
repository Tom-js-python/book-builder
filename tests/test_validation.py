from pathlib import Path

import pytest

from book_builder.manuscript import load_manuscript
from book_builder.metadata import load_metadata
from book_builder.models import Book, SupportingContent
from book_builder.validation import calculate_expected_page_count


@pytest.fixture
def book():
    fixtures_dir = Path(__file__).parent / "fixtures"

    metadata = load_metadata(fixtures_dir / "metadata.txt")

    manuscript = load_manuscript(fixtures_dir / "story.txt")

    metadata = metadata.model_copy(
        update={
            "story_page_count": manuscript.page_count,
            "total_page_count": 8,
        }
    )

    return Book(
        metadata=metadata,
        manuscript=manuscript,
    )


@pytest.fixture
def supporting_content():
    return SupportingContent(
        heading="Example Heading",
        paragraphs=["Example supporting content."],
    )


@pytest.mark.parametrize(
    ("printing", "backmatter_names", "expected"),
    [
        ("Single-Sided", [], 8),
        ("Single-Sided", ["MeetTheCats"], 10),
        ("Single-Sided", ["DrawYourOwnAdventure"], 10),
        (
            "Single-Sided",
            ["MeetTheCats", "DrawYourOwnAdventure"],
            12,
        ),
        ("Double-Sided", [], 5),
        ("Double-Sided", ["MeetTheCats"], 6),
        ("Double-Sided", ["DrawYourOwnAdventure"], 6),
        (
            "Double-Sided",
            ["MeetTheCats", "DrawYourOwnAdventure"],
            7,
        ),
    ],
)
def test_calculate_expected_page_count(
    book,
    supporting_content,
    printing,
    backmatter_names,
    expected,
):
    book.metadata.illustration_printing = printing

    book.backmatter = {name: supporting_content for name in backmatter_names}

    assert calculate_expected_page_count(book) == expected


@pytest.mark.parametrize(
    ("printing", "expected"),
    [
        ("single-sided", 8),
        ("SINGLE-SIDED", 8),
        ("  Single-Sided  ", 8),
        ("double-sided", 5),
        ("DOUBLE-SIDED", 5),
        ("  Double-Sided  ", 5),
    ],
)
def test_calculate_page_count_normalizes_printing(
    book,
    printing,
    expected,
):
    book.metadata.illustration_printing = printing

    assert calculate_expected_page_count(book) == expected


@pytest.mark.parametrize(
    "printing",
    [
        "",
        "Unknown",
        "Single Sided",
        "Double Sided",
        "Triple-Sided",
    ],
)
def test_calculate_page_count_invalid_printing(
    book,
    printing,
):
    book.metadata.illustration_printing = printing

    with pytest.raises(
        ValueError,
        match=("Unsupported illustration printing configuration"),
    ):
        calculate_expected_page_count(book)


def test_calculate_page_count_ignores_unknown_backmatter(
    book,
    supporting_content,
):
    book.backmatter = {
        "MeetTheCats": supporting_content,
        "DrawYourOwnAdventure": supporting_content,
        "AdditionalNotes": supporting_content,
    }

    assert calculate_expected_page_count(book) == 12


def test_calculate_page_count_ignores_declared_total(book):
    book.metadata.total_page_count = 100

    assert calculate_expected_page_count(book) == 8
