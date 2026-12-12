from pathlib import Path
from unittest.mock import patch

import pytest
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen.canvas import Canvas

from book_builder.manuscript import load_manuscript
from book_builder.metadata import load_metadata
from book_builder.models import Book
from book_builder.pdf_validation import (
    validate_generated_pdf,
    validate_pdf_metadata,
    validate_pdf_page_count,
    validate_pdf_page_dimensions,
)
from book_builder.validation import ValidationResult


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
def create_pdf(tmp_path):
    """Create a real PDF with configurable pages and metadata."""

    def create(
        *,
        page_count=8,
        page_size=(612, 792),
        page_sizes=None,
        title="The Enchanted Forest",
        author="Example Author",
    ):
        path = tmp_path / "interior.pdf"

        canvas = Canvas(
            str(path),
            pagesize=page_size,
        )

        canvas.setTitle(title)
        canvas.setAuthor(author)

        for index in range(page_count):
            if page_sizes is not None:
                canvas.setPageSize(page_sizes[index])

            canvas.drawString(
                36,
                36,
                f"Example page {index + 1}",
            )

            canvas.showPage()

        canvas.save()

        return path

    return create


def test_validate_correct_pdf_page_count(book, create_pdf):
    reader = PdfReader(create_pdf())
    result = ValidationResult()

    validate_pdf_page_count(reader, book, result)

    assert result.is_valid
    assert result.issues == []


@pytest.mark.parametrize("page_count", [6, 10])
def test_validate_incorrect_pdf_page_count(
    book,
    create_pdf,
    page_count,
):
    reader = PdfReader(create_pdf(page_count=page_count))
    result = ValidationResult()

    validate_pdf_page_count(reader, book, result)

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.warnings == []

    assert result.errors[0].message == (
        "Generated PDF page count does not match metadata: "
        f"expected 8, found {page_count}."
    )


def test_validate_correct_pdf_page_dimensions(book, create_pdf):
    reader = PdfReader(create_pdf())
    result = ValidationResult()

    validate_pdf_page_dimensions(reader, book, result)

    assert result.is_valid
    assert result.issues == []


@pytest.mark.parametrize(
    "page_size",
    [
        (600, 792),
        (612, 800),
        (792, 612),
    ],
)
def test_validate_incorrect_pdf_page_dimensions(
    book,
    create_pdf,
    page_size,
):
    reader = PdfReader(create_pdf(page_size=page_size))
    result = ValidationResult()

    validate_pdf_page_dimensions(reader, book, result)

    assert not result.is_valid
    assert len(result.errors) == 8
    assert result.warnings == []

    width, height = page_size

    assert [issue.message for issue in result.errors] == [
        f"Incorrect dimensions on PDF page {page_number}: "
        "expected 612.00 x 792.00 points, "
        f"found {width:.2f} x {height:.2f} points."
        for page_number in range(1, 9)
    ]


def test_validate_pdf_with_mixed_page_dimensions(
    book,
    create_pdf,
):
    page_sizes = [(612, 792)] * 8

    page_sizes[2] = (600, 792)
    page_sizes[6] = (612, 800)

    reader = PdfReader(create_pdf(page_sizes=page_sizes))
    result = ValidationResult()

    validate_pdf_page_dimensions(reader, book, result)

    assert not result.is_valid
    assert len(result.errors) == 2

    assert [issue.message for issue in result.errors] == [
        "Incorrect dimensions on PDF page 3: "
        "expected 612.00 x 792.00 points, "
        "found 600.00 x 792.00 points.",
        "Incorrect dimensions on PDF page 7: "
        "expected 612.00 x 792.00 points, "
        "found 612.00 x 800.00 points.",
    ]


def test_validate_pdf_dimensions_within_tolerance(
    book,
    create_pdf,
):
    reader = PdfReader(create_pdf(page_size=(612.005, 791.995)))
    result = ValidationResult()

    validate_pdf_page_dimensions(reader, book, result)

    assert result.is_valid
    assert result.issues == []


def test_validate_pdf_dimensions_outside_tolerance(
    book,
    create_pdf,
):
    reader = PdfReader(create_pdf(page_size=(612.02, 792)))
    result = ValidationResult()

    validate_pdf_page_dimensions(reader, book, result)

    assert not result.is_valid
    assert len(result.errors) == 8


def test_validate_correct_pdf_metadata(book, create_pdf):
    reader = PdfReader(create_pdf())
    result = ValidationResult()

    validate_pdf_metadata(reader, book, result)

    assert result.is_valid
    assert result.issues == []


def test_validate_incorrect_pdf_title(book, create_pdf):
    reader = PdfReader(create_pdf(title="Incorrect Title"))
    result = ValidationResult()

    validate_pdf_metadata(reader, book, result)

    assert result.is_valid
    assert result.errors == []
    assert len(result.warnings) == 1

    assert result.warnings[0].message == (
        "PDF title does not match book metadata: "
        "expected 'The Enchanted Forest', "
        "found 'Incorrect Title'."
    )


def test_validate_incorrect_pdf_author(book, create_pdf):
    reader = PdfReader(create_pdf(author="Incorrect Author"))
    result = ValidationResult()

    validate_pdf_metadata(reader, book, result)

    assert result.is_valid
    assert result.errors == []
    assert len(result.warnings) == 1

    assert result.warnings[0].message == (
        "PDF author does not match book metadata: "
        "expected 'Example Author', "
        "found 'Incorrect Author'."
    )


def test_validate_incorrect_pdf_title_and_author(
    book,
    create_pdf,
):
    reader = PdfReader(
        create_pdf(
            title="Incorrect Title",
            author="Incorrect Author",
        )
    )
    result = ValidationResult()

    validate_pdf_metadata(reader, book, result)

    assert result.is_valid
    assert result.errors == []
    assert len(result.warnings) == 2


def test_validate_missing_pdf_metadata(book, tmp_path):
    path = tmp_path / "no_metadata.pdf"

    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.metadata = None

    with path.open("wb") as pdf_file:
        writer.write(pdf_file)

    reader = PdfReader(path)

    assert reader.metadata is None

    result = ValidationResult()

    validate_pdf_metadata(reader, book, result)

    assert result.is_valid
    assert result.errors == []

    assert [issue.message for issue in result.warnings] == [
        "PDF title does not match book metadata: "
        "expected 'The Enchanted Forest', found None.",
        "PDF author does not match book metadata: "
        "expected 'Example Author', found None.",
    ]


def test_validate_generated_pdf_success(book, create_pdf):
    path = create_pdf()

    result = validate_generated_pdf(path, book)

    assert result.is_valid
    assert result.issues == []


def test_validate_generated_pdf_missing_file(book, tmp_path):
    path = tmp_path / "missing.pdf"

    result = validate_generated_pdf(path, book)

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.warnings == []

    assert result.errors[0].message == (f"Generated PDF not found: {path}")


def test_validate_generated_pdf_directory(book, tmp_path):
    result = validate_generated_pdf(tmp_path, book)

    assert not result.is_valid
    assert len(result.errors) == 1

    assert result.errors[0].message == (f"Generated PDF not found: {tmp_path}")


def test_validate_generated_pdf_empty_file(book, tmp_path):
    path = tmp_path / "empty.pdf"
    path.touch()

    result = validate_generated_pdf(path, book)

    assert not result.is_valid
    assert len(result.errors) == 1

    assert result.errors[0].message.startswith("Unable to read generated PDF:")


def test_validate_generated_pdf_invalid_file(book, tmp_path):
    path = tmp_path / "invalid.pdf"

    path.write_bytes(b"This is not a PDF document.")

    result = validate_generated_pdf(path, book)

    assert not result.is_valid
    assert len(result.errors) == 1

    assert result.errors[0].message.startswith("Unable to read generated PDF:")


def test_validate_generated_pdf_read_error(book, create_pdf):
    path = create_pdf()

    with patch.object(
        Path,
        "open",
        side_effect=PermissionError("Permission denied"),
    ):
        result = validate_generated_pdf(path, book)

    assert not result.is_valid
    assert len(result.errors) == 1

    assert result.errors[0].message == (
        "Unable to read generated PDF: Permission denied"
    )


def test_validate_generated_pdf_encrypted(book, tmp_path):
    path = tmp_path / "encrypted.pdf"

    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.encrypt("example-password")

    with path.open("wb") as pdf_file:
        writer.write(pdf_file)

    result = validate_generated_pdf(path, book)

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.warnings == []

    assert result.errors[0].message == ("Generated PDF is encrypted.")


def test_validate_generated_pdf_multiple_issues(
    book,
    create_pdf,
):
    path = create_pdf(
        page_count=6,
        page_size=(600, 800),
        title="Incorrect Title",
        author="Incorrect Author",
    )

    result = validate_generated_pdf(path, book)

    assert not result.is_valid
    assert len(result.errors) == 7
    assert len(result.warnings) == 2
    assert len(result.issues) == 9

    assert result.errors[0].message == (
        "Generated PDF page count does not match metadata: expected 8, found 6."
    )
