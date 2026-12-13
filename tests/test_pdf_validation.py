from pathlib import Path
from unittest.mock import patch

import pytest
import reportlab
from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError
from pypdf.generic import (
    ArrayObject,
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
    NumberObject,
)
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from book_builder.image_processing import (
    ArtworkDiagnostic,
    ImageDiagnostic,
    ImagePlacement,
    ImageResolution,
    SvgDiagnostic,
)
from book_builder.manuscript import load_manuscript
from book_builder.metadata import load_metadata
from book_builder.models import Book, SupportingContent
from book_builder.pdf_validation import (
    get_expected_blank_pages,
    get_used_font_names,
    is_font_embedded,
    is_pdf_page_blank,
    validate_generated_pdf,
    validate_pdf_artwork,
    validate_pdf_blank_pages,
    validate_pdf_fonts,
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
def embedded_font():
    """Register a TrueType font supplied with ReportLab."""
    font_path = Path(reportlab.__file__).parent / "fonts" / "Vera.ttf"

    font_name = "BookBuilderTestFont"

    pdfmetrics.registerFont(TTFont(font_name, str(font_path)))

    return font_name


@pytest.fixture
def create_pdf(tmp_path, embedded_font):
    """Create a real PDF with configurable pages and metadata."""

    def create(
        *,
        page_count=8,
        page_size=(612, 792),
        page_sizes=None,
        title="The Enchanted Forest",
        author="Example Author",
        blank_pages=None,
        font_name=None,
        raster_pages=None,
    ):
        path = tmp_path / "interior.pdf"

        if blank_pages is None:
            blank_pages = set(range(4, page_count + 1, 2))

        if raster_pages is None:
            raster_pages = set()

        if font_name is None:
            font_name = embedded_font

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
                canvas.setFont(font_name, 12)

                canvas.drawString(
                    36,
                    36,
                    f"Example page {page_number}",
                )

            if page_number in raster_pages:
                with Image.new("RGB", (600, 600), "black") as image:
                    canvas.drawImage(
                        ImageReader(image),
                        100,
                        100,
                        width=144,
                        height=144,
                    )

            canvas.showPage()

        canvas.save()

        return path

    return create


@pytest.fixture
def create_content_stream_pdf(tmp_path):
    """Create a PDF containing a supplied content stream."""

    def create(content):
        path = tmp_path / "content_stream.pdf"

        writer = PdfWriter()
        page = writer.add_blank_page(width=612, height=792)

        stream = DecodedStreamObject()
        stream.set_data(content)

        page[NameObject("/Contents")] = stream

        with path.open("wb") as pdf_file:
            writer.write(pdf_file)

        return path

    return create


@pytest.fixture
def create_image_diagnostic():
    """Create a raster artwork diagnostic for testing."""

    def create(
        *,
        page_number=3,
        horizontal_ppi=300.0,
        vertical_ppi=300.0,
    ):
        return ImageDiagnostic(
            path=Path("Image01.png"),
            page_number=page_number,
            placement=ImagePlacement(
                x=100,
                y=100,
                width=144,
                height=144,
            ),
            pixel_width=round(horizontal_ppi * 2),
            pixel_height=round(vertical_ppi * 2),
            resolution=ImageResolution(
                horizontal_ppi=horizontal_ppi,
                vertical_ppi=vertical_ppi,
            ),
        )

    return create


@pytest.fixture
def create_svg_diagnostic():
    """Create an SVG artwork diagnostic for testing."""

    def create(
        *,
        page_number=3,
        contains_image_elements=False,
    ):
        return SvgDiagnostic(
            path=Path("Image01.svg"),
            page_number=page_number,
            placement=ImagePlacement(
                x=100,
                y=100,
                width=144,
                height=144,
            ),
            contains_image_elements=contains_image_elements,
        )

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


def test_get_used_font_names_without_content(tmp_path):
    path = tmp_path / "blank.pdf"

    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)

    with path.open("wb") as pdf_file:
        writer.write(pdf_file)

    reader = PdfReader(path)

    assert get_used_font_names(reader.pages[0]) == set()


def test_get_used_font_names_blank_reportlab_page(create_pdf):
    reader = PdfReader(create_pdf())
    page = reader.pages[3]

    resources = page["/Resources"]
    fonts = resources["/Font"]

    assert len(fonts) > 0
    assert get_used_font_names(page) == set()


def test_get_used_font_names_with_embedded_font(create_pdf):
    reader = PdfReader(create_pdf())
    page = reader.pages[0]

    used_fonts = get_used_font_names(page)

    assert len(used_fonts) == 1

    fonts = page["/Resources"]["/Font"]
    font_name = next(iter(used_fonts))
    font = fonts[font_name]

    assert font["/Subtype"] == "/TrueType"
    assert is_font_embedded(font)


def test_get_used_font_names_ignores_unused_helvetica(create_pdf):
    reader = PdfReader(create_pdf())
    page = reader.pages[0]

    fonts = page["/Resources"]["/Font"]

    helvetica_names = {
        str(name)
        for name, font in fonts.items()
        if font.get_object().get("/BaseFont") == "/Helvetica"
    }

    assert helvetica_names

    used_fonts = get_used_font_names(page)

    assert used_fonts.isdisjoint(helvetica_names)


def test_get_used_font_names_with_helvetica(create_pdf):
    reader = PdfReader(create_pdf(font_name="Helvetica"))

    page = reader.pages[0]
    used_fonts = get_used_font_names(page)

    assert len(used_fonts) == 1

    fonts = page["/Resources"]["/Font"]
    font_name = next(iter(used_fonts))

    assert fonts[font_name]["/BaseFont"] == "/Helvetica"


def test_get_used_font_names_with_multiple_fonts(tmp_path):
    path = tmp_path / "multiple_fonts.pdf"

    canvas = Canvas(str(path), pagesize=(612, 792))

    canvas.setFont("Helvetica", 12)
    canvas.drawString(36, 700, "First font")

    canvas.setFont("Courier", 12)
    canvas.drawString(36, 650, "Second font")

    canvas.setFont("Helvetica", 12)
    canvas.drawString(36, 600, "First font again")

    canvas.showPage()
    canvas.save()

    reader = PdfReader(path)
    page = reader.pages[0]

    fonts = page["/Resources"]["/Font"]

    used_base_fonts = {
        str(fonts[name]["/BaseFont"]) for name in get_used_font_names(page)
    }

    assert used_base_fonts == {
        "/Helvetica",
        "/Courier",
    }


def test_get_used_font_names_restores_graphics_state(tmp_path):
    path = tmp_path / "graphics_state.pdf"

    canvas = Canvas(str(path), pagesize=(612, 792))

    canvas.setFont("Helvetica", 12)

    canvas.saveState()
    canvas.setFont("Courier", 12)
    canvas.restoreState()

    canvas.drawString(36, 700, "Restored font")

    canvas.showPage()
    canvas.save()

    reader = PdfReader(path)
    page = reader.pages[0]

    fonts = page["/Resources"]["/Font"]

    used_base_fonts = {
        str(fonts[name]["/BaseFont"]) for name in get_used_font_names(page)
    }

    assert used_base_fonts == {"/Helvetica"}


@pytest.mark.parametrize(
    "text_operation",
    [
        b"(Example) Tj",
        b"[(Example) 20 (text)] TJ",
        b"(Example) '",
        b'0 0 (Example) "',
    ],
)
def test_get_used_font_names_text_showing_operators(
    create_content_stream_pdf,
    text_operation,
):
    path = create_content_stream_pdf(b"BT /F1 12 Tf " + text_operation + b" ET")

    reader = PdfReader(path)

    assert get_used_font_names(reader.pages[0]) == {"/F1"}


def test_get_used_font_names_restores_previous_font(
    create_content_stream_pdf,
):
    path = create_content_stream_pdf(
        b"BT /F1 12 Tf ET q BT /F2 12 Tf ET Q BT (Example) Tj ET"
    )

    reader = PdfReader(path)

    assert get_used_font_names(reader.pages[0]) == {"/F1"}


def test_get_used_font_names_unmatched_restore(
    create_content_stream_pdf,
):
    path = create_content_stream_pdf(b"Q BT /F1 12 Tf (Example) Tj ET")

    reader = PdfReader(path)

    assert get_used_font_names(reader.pages[0]) == {"/F1"}


def test_get_used_font_names_without_selected_font(
    create_content_stream_pdf,
):
    path = create_content_stream_pdf(b"BT (Example) Tj ET")

    reader = PdfReader(path)

    with pytest.raises(
        PdfReadError,
        match="Text-showing operation has no selected font",
    ):
        get_used_font_names(reader.pages[0])


def test_is_font_embedded_with_truetype_font(create_pdf):
    reader = PdfReader(create_pdf())
    page = reader.pages[0]

    font_name = next(iter(get_used_font_names(page)))
    font = page["/Resources"]["/Font"][font_name]

    assert is_font_embedded(font) is True


def test_is_font_embedded_with_helvetica(create_pdf):
    reader = PdfReader(create_pdf(font_name="Helvetica"))

    page = reader.pages[0]
    font_name = next(iter(get_used_font_names(page)))
    font = page["/Resources"]["/Font"][font_name]

    assert is_font_embedded(font) is False


@pytest.mark.parametrize(
    "font_file_key",
    [
        "/FontFile",
        "/FontFile2",
        "/FontFile3",
    ],
)
def test_is_font_embedded_supported_font_file_keys(font_file_key):
    stream = DecodedStreamObject()
    stream.set_data(b"Example font program data")

    descriptor = DictionaryObject(
        {
            NameObject(font_file_key): stream,
        }
    )

    font = DictionaryObject(
        {
            NameObject("/FontDescriptor"): descriptor,
        }
    )

    assert is_font_embedded(font) is True


def test_is_font_embedded_without_font_descriptor():
    font = DictionaryObject()

    assert is_font_embedded(font) is False


def test_is_font_embedded_without_font_program():
    font = DictionaryObject(
        {
            NameObject("/FontDescriptor"): DictionaryObject(),
        }
    )

    assert is_font_embedded(font) is False


def test_is_font_embedded_with_empty_font_stream():
    stream = DecodedStreamObject()
    stream.set_data(b"")

    font = DictionaryObject(
        {
            NameObject("/FontDescriptor"): DictionaryObject(
                {
                    NameObject("/FontFile2"): stream,
                }
            ),
        }
    )

    assert is_font_embedded(font) is False


def test_is_font_embedded_with_invalid_font_program():
    font = DictionaryObject(
        {
            NameObject("/FontDescriptor"): DictionaryObject(
                {
                    NameObject("/FontFile2"): NumberObject(123),
                }
            ),
        }
    )

    assert is_font_embedded(font) is False


@pytest.mark.parametrize(
    ("embedded_descendants", "expected"),
    [
        ([True], True),
        ([False], False),
        ([True, True], True),
        ([True, False], False),
        ([], False),
    ],
)
def test_is_font_embedded_composite_font(
    embedded_descendants,
    expected,
):
    descendants = ArrayObject()

    for embedded in embedded_descendants:
        descriptor = DictionaryObject()

        if embedded:
            stream = DecodedStreamObject()
            stream.set_data(b"Example font program data")

            descriptor[NameObject("/FontFile2")] = stream

        descendant = DictionaryObject(
            {
                NameObject("/Subtype"): NameObject("/CIDFontType2"),
                NameObject("/FontDescriptor"): descriptor,
            }
        )

        descendants.append(descendant)

    font = DictionaryObject(
        {
            NameObject("/Subtype"): NameObject("/Type0"),
            NameObject("/DescendantFonts"): descendants,
        }
    )

    assert is_font_embedded(font) is expected


def test_is_font_embedded_composite_without_descendants():
    font = DictionaryObject(
        {
            NameObject("/Subtype"): NameObject("/Type0"),
        }
    )

    assert is_font_embedded(font) is False


def test_validate_pdf_fonts_with_embedded_fonts(create_pdf):
    reader = PdfReader(create_pdf())
    result = ValidationResult()

    validate_pdf_fonts(reader, result)

    assert result.is_valid
    assert result.issues == []


def test_validate_pdf_fonts_with_unembedded_fonts(create_pdf):
    reader = PdfReader(create_pdf(font_name="Helvetica"))

    result = ValidationResult()

    validate_pdf_fonts(reader, result)

    assert not result.is_valid
    assert len(result.errors) == 5
    assert result.warnings == []

    assert [issue.message for issue in result.errors] == [
        f"Font /Helvetica used on PDF page {page_number} is not embedded."
        for page_number in (1, 2, 3, 5, 7)
    ]


def test_validate_pdf_fonts_without_text(create_pdf):
    reader = PdfReader(create_pdf(blank_pages=set(range(1, 9))))

    result = ValidationResult()

    validate_pdf_fonts(reader, result)

    assert result.is_valid
    assert result.issues == []


def test_validate_pdf_fonts_with_undefined_resource(
    create_content_stream_pdf,
):
    path = create_content_stream_pdf(b"BT /MissingFont 12 Tf (Example) Tj ET")

    reader = PdfReader(path)
    result = ValidationResult()

    validate_pdf_fonts(reader, result)

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.warnings == []

    assert result.errors[0].message == (
        "PDF page 1 uses an undefined font resource: /MissingFont."
    )


def test_validate_pdf_fonts_reports_each_font_once(tmp_path):
    path = tmp_path / "repeated_font.pdf"

    canvas = Canvas(str(path), pagesize=(612, 792))

    canvas.setFont("Helvetica", 12)
    canvas.drawString(36, 700, "First line")
    canvas.drawString(36, 650, "Second line")
    canvas.drawString(36, 600, "Third line")

    canvas.showPage()
    canvas.save()

    reader = PdfReader(path)
    result = ValidationResult()

    validate_pdf_fonts(reader, result)

    assert not result.is_valid
    assert len(result.errors) == 1

    assert result.errors[0].message == (
        "Font /Helvetica used on PDF page 1 is not embedded."
    )


def test_validate_pdf_fonts_with_mixed_fonts(
    tmp_path,
    embedded_font,
):
    path = tmp_path / "mixed_fonts.pdf"

    canvas = Canvas(str(path), pagesize=(612, 792))

    canvas.setFont(embedded_font, 12)
    canvas.drawString(36, 700, "Embedded font")

    canvas.setFont("Helvetica", 12)
    canvas.drawString(36, 650, "Unembedded font")

    canvas.showPage()
    canvas.save()

    reader = PdfReader(path)
    result = ValidationResult()

    validate_pdf_fonts(reader, result)

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.warnings == []

    assert result.errors[0].message == (
        "Font /Helvetica used on PDF page 1 is not embedded."
    )


def test_validate_pdf_fonts_without_base_font_name(
    create_content_stream_pdf,
):
    path = create_content_stream_pdf(b"BT /F1 12 Tf (Example) Tj ET")

    reader = PdfReader(path)
    page = reader.pages[0]

    page[NameObject("/Resources")] = DictionaryObject(
        {
            NameObject("/Font"): DictionaryObject(
                {
                    NameObject("/F1"): DictionaryObject(),
                }
            ),
        }
    )

    result = ValidationResult()

    validate_pdf_fonts(reader, result)

    assert not result.is_valid
    assert len(result.errors) == 1

    assert result.errors[0].message == ("Font /F1 used on PDF page 1 is not embedded.")


def test_validate_generated_pdf_with_unembedded_fonts(
    book,
    create_pdf,
):
    path = create_pdf(font_name="Helvetica")

    result = validate_generated_pdf(path, book)

    assert not result.is_valid
    assert len(result.errors) == 5
    assert result.warnings == []

    assert [issue.message for issue in result.errors] == [
        f"Font /Helvetica used on PDF page {page_number} is not embedded."
        for page_number in (1, 2, 3, 5, 7)
    ]


def test_validate_generated_pdf_with_font_and_blank_page_errors(
    book,
    create_pdf,
):
    path = create_pdf(
        font_name="Helvetica",
        blank_pages={4, 8},
    )

    result = validate_generated_pdf(path, book)

    assert not result.is_valid
    assert len(result.errors) == 7
    assert result.warnings == []

    assert result.errors[0].message == (
        "PDF page 6 must be blank for single-sided illustration printing."
    )

    assert [issue.message for issue in result.errors[1:]] == [
        f"Font /Helvetica used on PDF page {page_number} is not embedded."
        for page_number in (1, 2, 3, 5, 6, 7)
    ]


@pytest.mark.parametrize("ppi", [300.0, 450.0, 600.0])
def test_validate_pdf_artwork_with_sufficient_resolution(
    create_pdf,
    create_image_diagnostic,
    ppi,
):
    reader = PdfReader(create_pdf(raster_pages={3}))

    diagnostic = create_image_diagnostic(
        horizontal_ppi=ppi,
        vertical_ppi=ppi,
    )

    result = ValidationResult()

    validate_pdf_artwork(reader, [diagnostic], result)

    assert result.is_valid
    assert result.issues == []


@pytest.mark.parametrize(
    ("horizontal_ppi", "vertical_ppi", "expected_ppi"),
    [
        (150.0, 150.0, 150.0),
        (248.3, 248.3, 248.3),
        (200.0, 400.0, 200.0),
        (400.0, 200.0, 200.0),
        (299.5, 300.0, 299.5),
    ],
)
def test_validate_pdf_artwork_with_insufficient_resolution(
    create_pdf,
    create_image_diagnostic,
    horizontal_ppi,
    vertical_ppi,
    expected_ppi,
):
    reader = PdfReader(create_pdf(raster_pages={3}))

    diagnostic = create_image_diagnostic(
        horizontal_ppi=horizontal_ppi,
        vertical_ppi=vertical_ppi,
    )

    result = ValidationResult()

    validate_pdf_artwork(reader, [diagnostic], result)

    assert result.is_valid
    assert result.errors == []
    assert len(result.warnings) == 1

    assert result.warnings[0].message == (
        "Raster artwork Image01.png on PDF page 3 has an "
        f"effective resolution of {expected_ppi:.1f} PPI, "
        "below the recommended 300 PPI."
    )


def test_validate_pdf_artwork_with_missing_raster_image(
    create_pdf,
    create_image_diagnostic,
):
    reader = PdfReader(create_pdf())
    diagnostic = create_image_diagnostic()
    result = ValidationResult()

    validate_pdf_artwork(reader, [diagnostic], result)

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.warnings == []

    assert result.errors[0].message == (
        "Raster artwork Image01.png was recorded on PDF "
        "page 3, but the page contains no raster images."
    )


def test_validate_pdf_artwork_with_missing_low_resolution_image(
    create_pdf,
    create_image_diagnostic,
):
    reader = PdfReader(create_pdf())

    diagnostic = create_image_diagnostic(
        horizontal_ppi=150.0,
        vertical_ppi=150.0,
    )

    result = ValidationResult()

    validate_pdf_artwork(reader, [diagnostic], result)

    assert not result.is_valid
    assert len(result.errors) == 1
    assert len(result.warnings) == 1


def test_validate_pdf_artwork_with_vector_illustration(
    tmp_path,
    create_svg_diagnostic,
):
    path = tmp_path / "vector.pdf"

    canvas = Canvas(str(path), pagesize=(612, 792))

    canvas.circle(200, 200, 100, stroke=1, fill=0)
    canvas.showPage()
    canvas.save()

    reader = PdfReader(path)

    diagnostic = create_svg_diagnostic(page_number=1)
    result = ValidationResult()

    assert len(reader.pages[0].images) == 0
    assert not is_pdf_page_blank(reader.pages[0])

    validate_pdf_artwork(reader, [diagnostic], result)

    assert result.is_valid
    assert result.issues == []


def test_validate_pdf_artwork_with_unexpected_raster_image(
    create_pdf,
    create_svg_diagnostic,
):
    reader = PdfReader(create_pdf(raster_pages={3}))

    diagnostic = create_svg_diagnostic(
        contains_image_elements=False,
    )

    result = ValidationResult()

    validate_pdf_artwork(reader, [diagnostic], result)

    assert result.is_valid
    assert result.errors == []
    assert len(result.warnings) == 1

    assert result.warnings[0].message == (
        "PDF page 3 containing SVG artwork Image01.svg also contains raster images."
    )


def test_validate_pdf_artwork_with_svg_image_elements(
    create_pdf,
    create_svg_diagnostic,
):
    reader = PdfReader(create_pdf())

    diagnostic = create_svg_diagnostic(
        contains_image_elements=True,
    )

    result = ValidationResult()

    validate_pdf_artwork(reader, [diagnostic], result)

    assert result.is_valid
    assert result.errors == []
    assert len(result.warnings) == 1

    assert result.warnings[0].message == (
        "SVG artwork Image01.svg on PDF page 3 contains image elements."
    )


def test_validate_pdf_artwork_with_svg_and_pdf_images(
    create_pdf,
    create_svg_diagnostic,
):
    reader = PdfReader(create_pdf(raster_pages={3}))

    diagnostic = create_svg_diagnostic(
        contains_image_elements=True,
    )

    result = ValidationResult()

    validate_pdf_artwork(reader, [diagnostic], result)

    assert result.is_valid
    assert result.errors == []

    assert [issue.message for issue in result.warnings] == [
        "SVG artwork Image01.svg on PDF page 3 contains image elements.",
        "PDF page 3 containing SVG artwork Image01.svg also contains raster images.",
    ]


@pytest.mark.parametrize("page_number", [-1, 0, 9, 100])
def test_validate_pdf_artwork_with_invalid_page_number(
    create_pdf,
    create_image_diagnostic,
    page_number,
):
    reader = PdfReader(create_pdf())

    diagnostic = create_image_diagnostic(
        page_number=page_number,
    )

    result = ValidationResult()

    validate_pdf_artwork(reader, [diagnostic], result)

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.warnings == []

    assert result.errors[0].message == (
        f"Artwork Image01.png refers to invalid PDF page "
        f"{page_number}; the PDF contains 8 pages."
    )


@pytest.mark.parametrize("page_number", [1, 8])
def test_validate_pdf_artwork_with_boundary_page_number(
    create_pdf,
    create_image_diagnostic,
    page_number,
):
    reader = PdfReader(create_pdf(raster_pages={page_number}))

    diagnostic = create_image_diagnostic(
        page_number=page_number,
    )

    result = ValidationResult()

    validate_pdf_artwork(reader, [diagnostic], result)

    assert result.is_valid
    assert result.issues == []


def test_validate_pdf_artwork_with_unsupported_diagnostic(
    create_pdf,
):
    reader = PdfReader(create_pdf())

    diagnostic = ArtworkDiagnostic(
        path=Path("Image01"),
        page_number=3,
        placement=ImagePlacement(
            x=100,
            y=100,
            width=144,
            height=144,
        ),
    )

    result = ValidationResult()

    validate_pdf_artwork(reader, [diagnostic], result)

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.warnings == []

    assert result.errors[0].message == (
        "Unsupported artwork diagnostic type: ArtworkDiagnostic."
    )


def test_validate_pdf_artwork_without_diagnostics(create_pdf):
    reader = PdfReader(create_pdf())
    result = ValidationResult()

    validate_pdf_artwork(reader, [], result)

    assert result.is_valid
    assert result.issues == []


def test_validate_pdf_artwork_with_multiple_diagnostics(
    create_pdf,
    create_image_diagnostic,
    create_svg_diagnostic,
):
    reader = PdfReader(create_pdf(raster_pages={3, 5}))

    diagnostics = [
        create_image_diagnostic(page_number=3),
        create_svg_diagnostic(page_number=5),
        create_image_diagnostic(page_number=7),
        create_svg_diagnostic(page_number=9),
    ]

    result = ValidationResult()

    validate_pdf_artwork(reader, diagnostics, result)

    assert not result.is_valid
    assert len(result.errors) == 2
    assert len(result.warnings) == 1

    assert [issue.message for issue in result.errors] == [
        "Raster artwork Image01.png was recorded on PDF "
        "page 7, but the page contains no raster images.",
        "Artwork Image01.svg refers to invalid PDF page 9; the PDF contains 8 pages.",
    ]

    assert result.warnings[0].message == (
        "PDF page 5 containing SVG artwork Image01.svg also contains raster images."
    )


def test_validate_generated_pdf_with_valid_artwork(
    book,
    create_pdf,
    create_image_diagnostic,
):
    path = create_pdf(raster_pages={3})

    diagnostics = [
        create_image_diagnostic(page_number=3),
    ]

    result = validate_generated_pdf(
        path,
        book,
        artwork_diagnostics=diagnostics,
    )

    assert result.is_valid
    assert result.issues == []


def test_validate_generated_pdf_with_artwork_warning(
    book,
    create_pdf,
    create_image_diagnostic,
):
    path = create_pdf(raster_pages={3})

    diagnostics = [
        create_image_diagnostic(
            horizontal_ppi=248.3,
            vertical_ppi=248.3,
        ),
    ]

    result = validate_generated_pdf(
        path,
        book,
        artwork_diagnostics=diagnostics,
    )

    assert result.is_valid
    assert result.errors == []
    assert len(result.warnings) == 1

    assert result.warnings[0].message == (
        "Raster artwork Image01.png on PDF page 3 has an "
        "effective resolution of 248.3 PPI, "
        "below the recommended 300 PPI."
    )


def test_validate_generated_pdf_with_artwork_error(
    book,
    create_pdf,
    create_image_diagnostic,
):
    path = create_pdf()

    diagnostics = [
        create_image_diagnostic(),
    ]

    result = validate_generated_pdf(
        path,
        book,
        artwork_diagnostics=diagnostics,
    )

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.warnings == []

    assert result.errors[0].message == (
        "Raster artwork Image01.png was recorded on PDF "
        "page 3, but the page contains no raster images."
    )


def test_validate_generated_pdf_with_combined_artwork_issues(
    book,
    create_pdf,
    create_image_diagnostic,
    create_svg_diagnostic,
):
    path = create_pdf(
        title="Incorrect Title",
        blank_pages={4, 8},
        raster_pages={3, 5},
    )

    diagnostics = [
        create_image_diagnostic(
            page_number=3,
            horizontal_ppi=150.0,
            vertical_ppi=150.0,
        ),
        create_svg_diagnostic(page_number=5),
        create_image_diagnostic(page_number=7),
    ]

    result = validate_generated_pdf(
        path,
        book,
        artwork_diagnostics=diagnostics,
    )

    assert not result.is_valid
    assert len(result.errors) == 2
    assert len(result.warnings) == 3
    assert len(result.issues) == 5

    assert [issue.message for issue in result.errors] == [
        "PDF page 6 must be blank for single-sided illustration printing.",
        "Raster artwork Image01.png was recorded on PDF "
        "page 7, but the page contains no raster images.",
    ]

    assert [issue.message for issue in result.warnings] == [
        "PDF title does not match book metadata: "
        "expected 'The Enchanted Forest', "
        "found 'Incorrect Title'.",
        "Raster artwork Image01.png on PDF page 3 has an "
        "effective resolution of 150.0 PPI, "
        "below the recommended 300 PPI.",
        "PDF page 5 containing SVG artwork Image01.svg also contains raster images.",
    ]
