from math import isclose
from pathlib import Path

from pypdf import PageObject, PdfReader
from pypdf.errors import PdfReadError

from book_builder.geometry import PageGeometry
from book_builder.models import Book
from book_builder.validation import (
    ValidationResult,
    calculate_expected_page_count,
)

PAGE_DIMENSION_TOLERANCE = 0.01
PDF_PAINTING_OPERATORS = frozenset(
    {
        # Text-showing operators.
        b"Tj",
        b"TJ",
        b"'",
        b'"',
        # Path-painting operators.
        b"S",
        b"s",
        b"f",
        b"F",
        b"f*",
        b"B",
        b"B*",
        b"b",
        b"b*",
        # External objects, inline images and shading.
        b"Do",
        b"INLINE IMAGE",
        b"sh",
    }
)


def validate_pdf_page_count(
    reader: PdfReader,
    book: Book,
    result: ValidationResult,
) -> None:
    """Validate the generated PDF's physical page count."""
    actual = len(reader.pages)
    expected = book.metadata.total_page_count

    if actual != expected:
        result.add_error(
            "Generated PDF page count does not match metadata: "
            f"expected {expected}, found {actual}."
        )


def validate_pdf_page_dimensions(
    reader: PdfReader,
    book: Book,
    result: ValidationResult,
) -> None:
    """Validate every PDF page against the configured trim size."""
    geometry = PageGeometry.from_metadata(book.metadata)

    for page_number, page in enumerate(reader.pages, start=1):
        width = float(page.mediabox.width)
        height = float(page.mediabox.height)

        width_matches = isclose(
            width,
            geometry.width,
            rel_tol=0,
            abs_tol=PAGE_DIMENSION_TOLERANCE,
        )

        height_matches = isclose(
            height,
            geometry.height,
            rel_tol=0,
            abs_tol=PAGE_DIMENSION_TOLERANCE,
        )

        if not (width_matches and height_matches):
            result.add_error(
                f"Incorrect dimensions on PDF page {page_number}: "
                f"expected {geometry.width:.2f} x "
                f"{geometry.height:.2f} points, "
                f"found {width:.2f} x {height:.2f} points."
            )


def validate_pdf_metadata(
    reader: PdfReader,
    book: Book,
    result: ValidationResult,
) -> None:
    """Validate the generated PDF's title and author."""
    metadata = reader.metadata

    actual_title = metadata.title if metadata is not None else None
    actual_author = metadata.author if metadata is not None else None

    expected_title = book.metadata.main_title
    expected_author = book.metadata.author

    if actual_title != expected_title:
        result.add_warning(
            "PDF title does not match book metadata: "
            f"expected {expected_title!r}, found {actual_title!r}."
        )

    if actual_author != expected_author:
        result.add_warning(
            "PDF author does not match book metadata: "
            f"expected {expected_author!r}, found {actual_author!r}."
        )


def get_expected_blank_pages(book: Book) -> list[int]:
    """Return the physical page numbers of required blank reverse pages."""
    expected_page_count = calculate_expected_page_count(book)

    printing = book.metadata.illustration_printing.strip().lower()

    if printing == "double-sided":
        return []

    return list(range(4, expected_page_count + 1, 2))


def is_pdf_page_blank(page: PageObject) -> bool:
    """Determine whether a PDF page contains any painting operations."""
    if page.annotations:
        return False

    contents = page.get_contents()

    if contents is None:
        return True

    return not any(
        operator in PDF_PAINTING_OPERATORS for _, operator in contents.operations
    )


def validate_pdf_blank_pages(
    reader: PdfReader,
    book: Book,
    result: ValidationResult,
) -> None:
    """Validate that all required blank reverse pages are blank."""
    expected_blank_pages = get_expected_blank_pages(book)
    actual_page_count = len(reader.pages)

    for page_number in expected_blank_pages:
        if page_number > actual_page_count:
            continue

        page = reader.pages[page_number - 1]

        if not is_pdf_page_blank(page):
            result.add_error(
                f"PDF page {page_number} must be blank "
                "for single-sided illustration printing."
            )


def validate_generated_pdf(
    pdf_path: Path,
    book: Book,
) -> ValidationResult:
    """Validate a generated interior PDF."""
    result = ValidationResult()

    if not pdf_path.is_file():
        result.add_error(f"Generated PDF not found: {pdf_path}")
        return result

    try:
        with pdf_path.open("rb") as pdf_file:
            reader = PdfReader(pdf_file)

            if reader.is_encrypted:
                result.add_error("Generated PDF is encrypted.")
                return result

            validate_pdf_page_count(reader, book, result)
            validate_pdf_page_dimensions(reader, book, result)
            validate_pdf_metadata(reader, book, result)
            validate_pdf_blank_pages(reader, book, result)

    except (OSError, PdfReadError) as exc:
        result.add_error(f"Unable to read generated PDF: {exc}")

    return result
