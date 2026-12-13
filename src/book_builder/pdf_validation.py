from collections.abc import Sequence
from math import isclose
from pathlib import Path

from pypdf import PageObject, PdfReader
from pypdf.errors import PdfReadError
from pypdf.generic import DictionaryObject, StreamObject

from book_builder.geometry import PageGeometry
from book_builder.image_processing import (
    ArtworkDiagnostic,
    ImageDiagnostic,
    SvgDiagnostic,
)
from book_builder.models import Book
from book_builder.validation import (
    ValidationResult,
    calculate_expected_page_count,
)

PAGE_DIMENSION_TOLERANCE = 0.01

MINIMUM_RASTER_PPI = 300.0

PDF_TEXT_SHOWING_OPERATORS = frozenset(
    {
        b"Tj",
        b"TJ",
        b"'",
        b'"',
    }
)

PDF_PAINTING_OPERATORS = PDF_TEXT_SHOWING_OPERATORS | frozenset(
    {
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

PDF_EMBEDDED_FONT_KEYS = (
    "/FontFile",
    "/FontFile2",
    "/FontFile3",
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


def get_used_font_names(page: PageObject) -> set[str]:
    """Return font resource names used by page-level text operations."""
    contents = page.get_contents()

    if contents is None:
        return set()

    used_fonts: set[str] = set()
    current_font: str | None = None
    font_stack: list[str | None] = []

    for operands, operator in contents.operations:
        if operator == b"Tf":
            current_font = str(operands[0])

        elif operator == b"q":
            font_stack.append(current_font)

        elif operator == b"Q":
            if font_stack:
                current_font = font_stack.pop()

        elif operator in PDF_TEXT_SHOWING_OPERATORS:
            if current_font is None:
                raise PdfReadError("Text-showing operation has no selected font.")

            used_fonts.add(current_font)

    return used_fonts


def is_font_embedded(font: DictionaryObject) -> bool:
    """Determine whether a font contains embedded font program data."""
    if font.get("/Subtype") == "/Type0":
        descendants = font.get("/DescendantFonts")

        if descendants is None:
            return False

        descendants = descendants.get_object()

        return bool(descendants) and all(
            is_font_embedded(descendant.get_object()) for descendant in descendants
        )

    descriptor = font.get("/FontDescriptor")

    if descriptor is None:
        return False

    descriptor = descriptor.get_object()

    for key in PDF_EMBEDDED_FONT_KEYS:
        font_file = descriptor.get(key)

        if font_file is None:
            continue

        font_file = font_file.get_object()

        if isinstance(font_file, StreamObject) and font_file.get_data():
            return True

    return False


def validate_pdf_fonts(
    reader: PdfReader,
    result: ValidationResult,
) -> None:
    """Validate that fonts used by page-level text are embedded."""
    for page_number, page in enumerate(reader.pages, start=1):
        used_fonts = get_used_font_names(page)

        if not used_fonts:
            continue

        resources = page.get("/Resources", DictionaryObject()).get_object()

        fonts = resources.get("/Font", DictionaryObject()).get_object()

        for font_name in sorted(used_fonts):
            font = fonts.get(font_name)

            if font is None:
                result.add_error(
                    f"PDF page {page_number} uses an undefined "
                    f"font resource: {font_name}."
                )
                continue

            font = font.get_object()

            if not is_font_embedded(font):
                base_font = font.get("/BaseFont", font_name)

                result.add_error(
                    f"Font {base_font} used on PDF page {page_number} is not embedded."
                )


def validate_pdf_artwork(
    reader: PdfReader,
    diagnostics: Sequence[ArtworkDiagnostic],
    result: ValidationResult,
) -> None:
    """Validate artwork quality and consistency with the generated PDF."""
    page_count = len(reader.pages)

    for diagnostic in diagnostics:
        page_number = diagnostic.page_number
        filename = diagnostic.path.name

        if not 1 <= page_number <= page_count:
            result.add_error(
                f"Artwork {filename} refers to invalid PDF page "
                f"{page_number}; the PDF contains {page_count} pages."
            )
            continue

        page = reader.pages[page_number - 1]

        if isinstance(diagnostic, ImageDiagnostic):
            minimum_ppi = diagnostic.resolution.minimum_ppi

            if minimum_ppi < MINIMUM_RASTER_PPI:
                result.add_warning(
                    f"Raster artwork {filename} on PDF page "
                    f"{page_number} has an effective resolution of "
                    f"{minimum_ppi:.1f} PPI, below the recommended "
                    f"{MINIMUM_RASTER_PPI:.0f} PPI."
                )

            if len(page.images) == 0:
                result.add_error(
                    f"Raster artwork {filename} was recorded on PDF "
                    f"page {page_number}, but the page contains "
                    "no raster images."
                )

        elif isinstance(diagnostic, SvgDiagnostic):
            if diagnostic.contains_image_elements:
                result.add_warning(
                    f"SVG artwork {filename} on PDF page "
                    f"{page_number} contains image elements."
                )

            if len(page.images) > 0:
                result.add_warning(
                    f"PDF page {page_number} containing SVG artwork "
                    f"{filename} also contains raster images."
                )

        else:
            result.add_error(
                f"Unsupported artwork diagnostic type: {type(diagnostic).__name__}."
            )


def validate_generated_pdf(
    pdf_path: Path,
    book: Book,
    *,
    artwork_diagnostics: Sequence[ArtworkDiagnostic] = (),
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
            validate_pdf_fonts(reader, result)
            validate_pdf_artwork(
                reader,
                artwork_diagnostics,
                result,
            )

    except (OSError, PdfReadError) as exc:
        result.add_error(f"Unable to read generated PDF: {exc}")

    return result
