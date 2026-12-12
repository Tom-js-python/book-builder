from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from book_builder.manuscript import load_manuscript
from book_builder.metadata import load_metadata
from book_builder.models import Book, SupportingContent
from book_builder.pdf_validation import (
    get_expected_blank_pages,
    is_pdf_page_blank,
    validate_generated_pdf,
    validate_pdf_blank_pages,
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
        blank_pages=None,
    ):
        path = tmp_path / "interior.pdf"

        if blank_pages is None:
            blank_pages = set(range(4, page_count + 1, 2))

        canvas = Canvas(
            str(path),
            pagesize=page_size,
        )

        canvas.setTitle(title)
        canvas.setAuthor(author)

        for index in range(page_count):
            if page_sizes is not None:
                canvas.setPageSize(page_sizes[index])

            page_number = index + 1

            if page_number not in blank_pages:
                canvas.drawString(
                    36,
                    36,
                    f"Example page {page_number}",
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


@pytest.mark.parametrize(
    ("printing", "backmatter_names", "expected"),
    [
        ("Single-Sided", [], [4, 6, 8]),
        ("Single-Sided", ["MeetTheCats"], [4, 6, 8, 10]),
        ("Single-Sided", ["DrawYourOwnAdventure"], [4, 6, 8, 10]),
        (
            "Single-Sided",
            ["MeetTheCats", "DrawYourOwnAdventure"],
            [4, 6, 8, 10, 12],
        ),
        ("Double-Sided", [], []),
        ("Double-Sided", ["MeetTheCats"], []),
        ("Double-Sided", ["DrawYourOwnAdventure"], []),
        (
            "Double-Sided",
            ["MeetTheCats", "DrawYourOwnAdventure"],
            [],
        ),
    ],
)
def test_get_expected_blank_pages(
    book,
    printing,
    backmatter_names,
    expected,
):
    book.metadata.illustration_printing = printing

    book.backmatter = {
        name: SupportingContent(
            heading="Example Heading",
            paragraphs=["Example supporting content."],
        )
        for name in backmatter_names
    }

    assert get_expected_blank_pages(book) == expected


@pytest.mark.parametrize(
    ("printing", "expected"),
    [
        ("single-sided", [4, 6, 8]),
        ("SINGLE-SIDED", [4, 6, 8]),
        ("  Single-Sided  ", [4, 6, 8]),
        ("double-sided", []),
        ("DOUBLE-SIDED", []),
        ("  Double-Sided  ", []),
    ],
)
def test_get_expected_blank_pages_normalizes_printing(
    book,
    printing,
    expected,
):
    book.metadata.illustration_printing = printing

    assert get_expected_blank_pages(book) == expected


def test_get_expected_blank_pages_invalid_printing(book):
    book.metadata.illustration_printing = "Unknown"

    with pytest.raises(
        ValueError,
        match="Unsupported illustration printing configuration",
    ):
        get_expected_blank_pages(book)


def test_get_expected_blank_pages_ignores_declared_total(book):
    book.metadata.total_page_count = 100

    assert get_expected_blank_pages(book) == [4, 6, 8]


def test_get_expected_blank_pages_ignores_unknown_backmatter(book):
    book.backmatter["AdditionalNotes"] = SupportingContent(
        heading="Additional Notes",
        paragraphs=["Example supporting content."],
    )

    assert get_expected_blank_pages(book) == [4, 6, 8]


def test_is_pdf_page_blank_without_content_stream(tmp_path):
    path = tmp_path / "blank.pdf"

    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)

    with path.open("wb") as pdf_file:
        writer.write(pdf_file)

    reader = PdfReader(path)
    page = reader.pages[0]

    assert page.get_contents() is None
    assert is_pdf_page_blank(page) is True


def test_is_pdf_page_blank_reportlab_page(create_pdf):
    reader = PdfReader(create_pdf())
    page = reader.pages[3]

    contents = page.get_contents()

    assert contents is not None
    assert len(contents.operations) > 0

    assert is_pdf_page_blank(page) is True


def test_is_pdf_page_blank_with_graphics_settings(tmp_path):
    path = tmp_path / "graphics_settings.pdf"

    canvas = Canvas(str(path), pagesize=(612, 792))

    canvas.saveState()
    canvas.setLineWidth(2)
    canvas.setStrokeColorRGB(0, 0, 0)
    canvas.setFillColorRGB(0, 0, 0)
    canvas.translate(36, 36)
    canvas.restoreState()

    canvas.showPage()
    canvas.save()

    reader = PdfReader(path)

    assert is_pdf_page_blank(reader.pages[0]) is True


def test_is_pdf_page_blank_with_unpainted_path(tmp_path):
    path = tmp_path / "unpainted_path.pdf"

    canvas = Canvas(str(path), pagesize=(612, 792))

    drawing_path = canvas.beginPath()
    drawing_path.moveTo(100, 100)
    drawing_path.lineTo(200, 200)

    canvas.drawPath(drawing_path, stroke=0, fill=0)

    canvas.showPage()
    canvas.save()

    reader = PdfReader(path)

    assert is_pdf_page_blank(reader.pages[0]) is True


def test_is_pdf_page_blank_with_text(create_pdf):
    reader = PdfReader(create_pdf())
    page = reader.pages[0]

    assert page.extract_text().strip()
    assert is_pdf_page_blank(page) is False


@pytest.mark.parametrize(
    ("stroke", "fill"),
    [
        (1, 0),
        (0, 1),
        (1, 1),
    ],
)
def test_is_pdf_page_blank_with_vector_artwork(
    tmp_path,
    stroke,
    fill,
):
    path = tmp_path / "vector_artwork.pdf"

    canvas = Canvas(str(path), pagesize=(612, 792))

    canvas.rect(
        100,
        100,
        200,
        150,
        stroke=stroke,
        fill=fill,
    )

    canvas.showPage()
    canvas.save()

    reader = PdfReader(path)
    page = reader.pages[0]

    assert page.extract_text().strip() == ""
    assert len(page.images) == 0

    assert is_pdf_page_blank(page) is False


@pytest.mark.parametrize("inline", [False, True])
def test_is_pdf_page_blank_with_raster_image(tmp_path, inline):
    path = tmp_path / "raster_image.pdf"

    canvas = Canvas(str(path), pagesize=(612, 792))

    with Image.new("RGB", (100, 100), "black") as image:
        if inline:
            canvas.drawInlineImage(
                image,
                100,
                100,
                width=100,
                height=100,
            )
        else:
            canvas.drawImage(
                ImageReader(image),
                100,
                100,
                width=100,
                height=100,
            )

    canvas.showPage()
    canvas.save()

    reader = PdfReader(path)

    assert is_pdf_page_blank(reader.pages[0]) is False


def test_is_pdf_page_blank_with_form_xobject(tmp_path):
    path = tmp_path / "form.pdf"

    canvas = Canvas(str(path), pagesize=(612, 792))

    canvas.beginForm("ExampleForm")
    canvas.circle(100, 100, 50, stroke=1, fill=0)
    canvas.endForm()

    canvas.doForm("ExampleForm")

    canvas.showPage()
    canvas.save()

    reader = PdfReader(path)
    page = reader.pages[0]

    assert page.extract_text().strip() == ""
    assert len(page.images) == 0
    assert is_pdf_page_blank(page) is False


def test_is_pdf_page_blank_with_annotation(tmp_path):
    path = tmp_path / "annotation.pdf"

    canvas = Canvas(str(path), pagesize=(612, 792))

    canvas.textAnnotation(
        "Example annotation",
        Rect=(100, 100, 150, 150),
    )

    canvas.showPage()
    canvas.save()

    reader = PdfReader(path)
    page = reader.pages[0]

    assert page.annotations
    assert is_pdf_page_blank(page) is False


def test_validate_correct_pdf_blank_pages(book, create_pdf):
    reader = PdfReader(create_pdf())
    result = ValidationResult()

    validate_pdf_blank_pages(reader, book, result)

    assert result.is_valid
    assert result.issues == []


def test_validate_pdf_with_one_nonblank_reverse(book, create_pdf):
    reader = PdfReader(create_pdf(blank_pages={4, 8}))
    result = ValidationResult()

    validate_pdf_blank_pages(reader, book, result)

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.warnings == []

    assert result.errors[0].message == (
        "PDF page 6 must be blank for single-sided illustration printing."
    )


def test_validate_pdf_with_no_blank_reverse_pages(book, create_pdf):
    reader = PdfReader(create_pdf(blank_pages=set()))
    result = ValidationResult()

    validate_pdf_blank_pages(reader, book, result)

    assert not result.is_valid
    assert len(result.errors) == 3
    assert result.warnings == []

    assert [issue.message for issue in result.errors] == [
        f"PDF page {page_number} must be blank for single-sided illustration printing."
        for page_number in (4, 6, 8)
    ]


def test_validate_pdf_blank_pages_double_sided(book, create_pdf):
    book.metadata.illustration_printing = "Double-Sided"
    book.metadata.total_page_count = 5

    reader = PdfReader(
        create_pdf(
            page_count=5,
            blank_pages=set(),
        )
    )

    result = ValidationResult()

    validate_pdf_blank_pages(reader, book, result)

    assert result.is_valid
    assert result.issues == []


def test_validate_pdf_blank_pages_missing_pages(book, create_pdf):
    reader = PdfReader(create_pdf(page_count=5))
    result = ValidationResult()

    validate_pdf_blank_pages(reader, book, result)

    assert result.is_valid
    assert result.issues == []


def test_validate_generated_pdf_nonblank_reverse(book, create_pdf):
    path = create_pdf(blank_pages={4, 8})

    result = validate_generated_pdf(path, book)

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.warnings == []

    assert result.errors[0].message == (
        "PDF page 6 must be blank for single-sided illustration printing."
    )


def test_validate_generated_pdf_missing_blank_pages(book, create_pdf):
    path = create_pdf(page_count=5)

    result = validate_generated_pdf(path, book)

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.warnings == []

    assert result.errors[0].message == (
        "Generated PDF page count does not match metadata: expected 8, found 5."
    )


def test_validate_generated_pdf_double_sided(book, create_pdf):
    book.metadata.illustration_printing = "Double-Sided"
    book.metadata.total_page_count = 5

    path = create_pdf(
        page_count=5,
        blank_pages=set(),
    )

    result = validate_generated_pdf(path, book)

    assert result.is_valid
    assert result.issues == []
