from pathlib import Path
from unittest.mock import call, patch

import pytest
from PIL import Image
from pypdf import PdfReader
from reportlab.lib.styles import ParagraphStyle

from book_builder.book import load_book
from book_builder.geometry import PageGeometry
from book_builder.image_processing import (
    ArtworkDiagnostic,
    ImageDiagnostic,
    SvgDiagnostic,
)
from book_builder.pdf_builder import (
    build_interior,
    build_title_page,
    render_interior,
)
from book_builder.typography import FONT_VARIANTS
from book_builder.validation import (
    BookValidationError,
    ValidationResult,
)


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
    frontmatter_dir = tmp_path / "frontmatter"
    illustrations_dir = tmp_path / "illustrations"

    metadata_dir.mkdir()
    manuscript_dir.mkdir()
    frontmatter_dir.mkdir()
    illustrations_dir.mkdir()

    (metadata_dir / "metadata.txt").write_text(
        metadata_text,
        encoding="utf-8",
    )

    (manuscript_dir / "story.txt").write_text(
        manuscript_text,
        encoding="utf-8",
    )

    with Image.new("RGB", (200, 300), "white") as image:
        image.save(frontmatter_dir / "TitleIllustration.png")

    for page_number in range(1, 4):
        with Image.new(
            "RGB",
            (200 + page_number * 10, 300),
            "white",
        ) as image:
            image.save(illustrations_dir / f"Image{page_number:02d}.png")

    return tmp_path


@pytest.fixture
def book_with_copyright(book_dir):
    fixtures_dir = Path(__file__).parent / "fixtures"

    copyright_text = (fixtures_dir / "copyright.txt").read_text(encoding="utf-8")

    copyright_path = book_dir / "frontmatter" / "copyright.txt"

    copyright_path.write_text(
        copyright_text,
        encoding="utf-8",
    )

    return book_dir


@pytest.fixture
def builtin_pdf_fonts():
    """Substitute built-in fonts for external font files."""
    font_mapping = {
        "Nunito-Regular": "Helvetica",
        "Nunito-SemiBold": "Helvetica-Bold",
        "Nunito-Bold": "Helvetica-Bold",
        "Nunito-ExtraBold": "Helvetica-Bold",
        "Nunito-Italic": "Helvetica-Oblique",
        "Nunito-BoldItalic": "Helvetica-BoldOblique",
    }

    def create_test_style(*args, **kwargs):
        kwargs["fontName"] = font_mapping[kwargs["fontName"]]

        return ParagraphStyle(*args, **kwargs)

    with (
        patch("book_builder.pdf_builder.register_fonts"),
        patch(
            "book_builder.page_layouts.ParagraphStyle",
            side_effect=create_test_style,
        ),
    ):
        yield


@pytest.fixture
def book_with_meet_the_cats(book_with_copyright):
    book_dir = book_with_copyright

    fixtures_dir = Path(__file__).parent / "fixtures"

    backmatter_dir = book_dir / "backmatter"
    backmatter_dir.mkdir()

    content = (fixtures_dir / "MeetTheCats.txt").read_text(encoding="utf-8")

    (backmatter_dir / "MeetTheCats.txt").write_text(
        content,
        encoding="utf-8",
    )

    with Image.new(
        "RGB",
        (600, 300),
        (120, 80, 40),
    ) as image:
        image.save(backmatter_dir / "MeetTheCats.png")

    metadata_path = book_dir / "metadata" / "metadata.txt"

    text = metadata_path.read_text(encoding="utf-8")

    text += "\nPhoto Brightness: 1.2\nPhoto Contrast: 0.95\n"

    metadata_path.write_text(text, encoding="utf-8")

    return book_dir


@pytest.fixture
def book_with_svg_illustrations(book_with_meet_the_cats):
    book_dir = book_with_meet_the_cats

    metadata_path = book_dir / "metadata" / "metadata.txt"

    text = metadata_path.read_text(encoding="utf-8")

    text = text.replace(
        "Title Illustration: TitleIllustration.png",
        "Title Illustration: TitleIllustration.svg",
    )

    text = text.replace(
        "Total Page Count: 46",
        "Total Page Count: 10",
    )

    text += "\nIllustration Directory: illustrations_vector\nIllustration Format: SVG\n"

    metadata_path.write_text(text, encoding="utf-8")

    svg_content = """
<svg xmlns="http://www.w3.org/2000/svg"
     width="200pt"
     height="300pt"
     viewBox="0 0 200 300">
    <rect x="10" y="10" width="180" height="280"
          fill="none" stroke="black" stroke-width="2"/>
    <circle cx="100" cy="150" r="50"
            fill="none" stroke="black" stroke-width="2"/>
</svg>
""".strip()

    title_path = book_dir / "frontmatter" / "TitleIllustration.svg"

    title_path.write_text(svg_content, encoding="utf-8")

    illustrations_dir = book_dir / "illustrations_vector"
    illustrations_dir.mkdir()

    for page_number in range(1, 4):
        path = illustrations_dir / f"Image{page_number:02d}.svg"

        path.write_text(svg_content, encoding="utf-8")

    return book_dir


@pytest.fixture(autouse=True)
def mock_book_validation(request, monkeypatch):
    """Mock validation unless a test requires real validation."""
    if request.node.get_closest_marker("real_validation"):
        return

    monkeypatch.setattr(
        "book_builder.pdf_builder.validate_book",
        lambda *args, **kwargs: ValidationResult(),
    )


@pytest.fixture
def valid_interior(book_with_copyright, tmp_path):
    book_dir = book_with_copyright

    metadata_path = book_dir / "metadata" / "metadata.txt"
    metadata_text = metadata_path.read_text(encoding="utf-8")

    metadata_text = metadata_text.replace(
        "Total Page Count: 46",
        "Total Page Count: 8",
    )

    metadata_text = metadata_text.replace(
        "ISBN: TBD",
        "ISBN: 9781234567897",
    )

    metadata_path.write_text(
        metadata_text,
        encoding="utf-8",
    )

    fonts_dir = tmp_path / "fonts"
    family_dir = fonts_dir / "Nunito"
    family_dir.mkdir(parents=True)

    for variant in FONT_VARIANTS:
        font_path = family_dir / f"Nunito-{variant}.ttf"
        font_path.touch()

    return book_dir, fonts_dir


def test_build_title_page(book_dir, tmp_path):
    fonts_dir = tmp_path / "fonts"
    output_path = book_dir / "output" / "title_page.pdf"

    with (
        patch("book_builder.pdf_builder.register_fonts") as mock_register_fonts,
        patch("book_builder.pdf_builder.Canvas") as mock_canvas_class,
        patch("book_builder.pdf_builder.draw_title_page") as mock_draw_title_page,
    ):
        result = build_title_page(
            book_dir,
            fonts_dir,
            output_path,
        )

    assert result == output_path
    assert output_path.parent.is_dir()

    mock_register_fonts.assert_called_once_with(
        fonts_dir,
        "Nunito",
    )

    mock_canvas_class.assert_called_once_with(
        str(output_path),
        pagesize=(612, 792),
    )

    canvas = mock_canvas_class.return_value

    canvas.setTitle.assert_called_once_with("The Enchanted Forest")

    canvas.setAuthor.assert_called_once_with("Example Author")

    mock_draw_title_page.assert_called_once()

    (
        actual_canvas,
        metadata,
        geometry,
        illustration_path,
    ) = mock_draw_title_page.call_args.args

    assert actual_canvas is canvas
    assert metadata.main_title == "The Enchanted Forest"

    assert geometry == PageGeometry(
        width=612,
        height=792,
        margin=36,
    )

    assert illustration_path == (book_dir / "frontmatter" / "TitleIllustration.png")

    canvas.showPage.assert_called_once_with()
    canvas.save.assert_called_once_with()


def test_build_title_page_without_illustration(
    book_dir,
    tmp_path,
):
    metadata_path = book_dir / "metadata" / "metadata.txt"

    text = metadata_path.read_text(encoding="utf-8")

    text = text.replace(
        "Title Illustration: TitleIllustration.png",
        "Title Illustration: None",
    )

    metadata_path.write_text(text, encoding="utf-8")

    output_path = book_dir / "output" / "title_page.pdf"

    with (
        patch("book_builder.pdf_builder.register_fonts"),
        patch("book_builder.pdf_builder.Canvas"),
        patch("book_builder.pdf_builder.draw_title_page") as mock_draw_title_page,
    ):
        result = build_title_page(
            book_dir,
            tmp_path / "fonts",
            output_path,
        )

    assert result == output_path

    mock_draw_title_page.assert_called_once()

    assert mock_draw_title_page.call_args.args[3] is None


def test_generate_real_title_page(
    book_dir,
    tmp_path,
    builtin_pdf_fonts,
):
    output_path = book_dir / "output" / "title_page.pdf"

    result = build_title_page(
        book_dir,
        tmp_path / "fonts",
        output_path,
    )

    assert result == output_path
    assert output_path.is_file()
    assert output_path.stat().st_size > 0

    reader = PdfReader(output_path)

    assert len(reader.pages) == 1

    page = reader.pages[0]

    assert float(page.mediabox.width) == 612
    assert float(page.mediabox.height) == 792

    text = " ".join(page.extract_text().split())

    assert "The Magical Adventures" in text
    assert "The Enchanted Forest" in text
    assert "A Story and Colouring Book" in text
    assert "Created by Example Author" in text

    assert reader.metadata.title == "The Enchanted Forest"
    assert reader.metadata.author == "Example Author"

    assert len(page.images) == 1


def test_generated_pdf_preserves_title_line_break(
    book_dir,
    tmp_path,
    builtin_pdf_fonts,
):
    metadata_path = book_dir / "metadata" / "metadata.txt"

    text = metadata_path.read_text(encoding="utf-8")

    text += "\nTitle Page Title: The Enchanted\\nForest\n"

    metadata_path.write_text(text, encoding="utf-8")

    output_path = book_dir / "output" / "title_page.pdf"

    build_title_page(
        book_dir,
        tmp_path / "fonts",
        output_path,
    )

    reader = PdfReader(output_path)

    lines = [line.strip() for line in reader.pages[0].extract_text().splitlines()]

    assert "The Enchanted" in lines
    assert "Forest" in lines

    assert lines.index("Forest") == (lines.index("The Enchanted") + 1)

    assert reader.metadata.title == "The Enchanted Forest"


def test_build_interior(book_with_copyright, tmp_path):
    book_dir = book_with_copyright
    fonts_dir = tmp_path / "fonts"
    output_path = book_dir / "output" / "interior.pdf"

    with (
        patch("book_builder.pdf_builder.register_fonts") as mock_register_fonts,
        patch("book_builder.pdf_builder.Canvas") as mock_canvas_class,
        patch("book_builder.pdf_builder.draw_title_page") as mock_draw_title,
        patch("book_builder.pdf_builder.draw_copyright_page") as mock_draw_copyright,
        patch("book_builder.pdf_builder.draw_story_page") as mock_draw_story,
    ):
        canvas = mock_canvas_class.return_value

        canvas.attach_mock(mock_draw_title, "draw_title")
        canvas.attach_mock(
            mock_draw_copyright,
            "draw_copyright",
        )
        canvas.attach_mock(mock_draw_story, "draw_story")

        result = build_interior(
            book_dir,
            fonts_dir,
            output_path,
        )

    assert result == output_path
    assert output_path.parent.is_dir()

    mock_register_fonts.assert_called_once_with(
        fonts_dir,
        "Nunito",
    )

    mock_canvas_class.assert_called_once_with(
        str(output_path),
        pagesize=(612, 792),
    )

    canvas.setTitle.assert_called_once_with("The Enchanted Forest")

    canvas.setAuthor.assert_called_once_with("Example Author")

    mock_draw_title.assert_called_once()
    mock_draw_copyright.assert_called_once()

    (
        title_canvas,
        metadata,
        geometry,
        illustration_path,
    ) = mock_draw_title.call_args.args

    assert title_canvas is canvas
    assert metadata.main_title == "The Enchanted Forest"

    assert geometry == PageGeometry(
        width=612,
        height=792,
        margin=36,
    )

    assert illustration_path == (book_dir / "frontmatter" / "TitleIllustration.png")

    (
        copyright_canvas,
        copyright_metadata,
        copyright_geometry,
        copyright_content,
    ) = mock_draw_copyright.call_args.args

    assert copyright_canvas is canvas
    assert copyright_metadata is metadata
    assert copyright_geometry is geometry

    assert copyright_content.heading == ("The Enchanted Forest")

    assert "First edition, 2026" in (copyright_content.paragraphs)

    assert mock_draw_story.call_count == 3

    expected_calls = [
        call.setTitle("The Enchanted Forest"),
        call.setAuthor("Example Author"),
        call.draw_title(
            canvas,
            metadata,
            geometry,
            illustration_path,
        ),
        call.showPage(),
        call.draw_copyright(
            canvas,
            metadata,
            geometry,
            copyright_content,
        ),
        call.showPage(),
    ]

    for page_number, story_call in enumerate(
        mock_draw_story.call_args_list,
        start=1,
    ):
        (
            story_canvas,
            story_metadata,
            story_geometry,
            story_page,
            story_illustration_path,
        ) = story_call.args

        assert story_canvas is canvas
        assert story_metadata is metadata
        assert story_geometry is geometry

        assert story_page.page_number == page_number

        expected_path = book_dir / "illustrations" / f"Image{page_number:02d}.png"

        assert story_illustration_path == expected_path

        expected_calls.extend(
            [
                call.draw_story(
                    canvas,
                    metadata,
                    geometry,
                    story_page,
                    expected_path,
                ),
                call.showPage(),
                call.showPage(),
            ]
        )

    expected_calls.append(call.save())

    assert canvas.showPage.call_count == 8
    canvas.save.assert_called_once_with()

    assert canvas.mock_calls == expected_calls


@pytest.mark.parametrize(
    ("directory", "illustration_format"),
    [
        ("illustrations_vector", "SVG"),
        ("artwork/story", "PNG"),
        ("illustrations", "SVG"),
    ],
)
def test_build_interior_configured_illustration_paths(
    book_with_copyright,
    tmp_path,
    directory,
    illustration_format,
):
    book_dir = book_with_copyright

    metadata_path = book_dir / "metadata" / "metadata.txt"

    text = metadata_path.read_text(encoding="utf-8")

    text += (
        f"\nIllustration Directory: {directory}\n"
        f"Illustration Format: {illustration_format}\n"
    )

    metadata_path.write_text(text, encoding="utf-8")

    output_path = book_dir / "output" / "interior.pdf"

    with (
        patch("book_builder.pdf_builder.register_fonts"),
        patch("book_builder.pdf_builder.Canvas") as mock_canvas,
        patch("book_builder.pdf_builder.draw_title_page") as mock_draw_title,
        patch("book_builder.pdf_builder.draw_copyright_page"),
        patch("book_builder.pdf_builder.draw_story_page") as mock_draw_story,
    ):
        result = build_interior(
            book_dir,
            tmp_path / "fonts",
            output_path,
        )

    assert result == output_path

    expected_paths = [
        book_dir / directory / f"Image{page_number:02d}.{illustration_format.lower()}"
        for page_number in range(1, 4)
    ]

    actual_paths = [story_call.args[4] for story_call in mock_draw_story.call_args_list]

    assert actual_paths == expected_paths

    assert mock_draw_title.call_args.args[3] == (
        book_dir / "frontmatter" / "TitleIllustration.png"
    )

    canvas = mock_canvas.return_value

    assert canvas.showPage.call_count == 8
    canvas.save.assert_called_once_with()


def test_build_interior_missing_copyright(
    book_dir,
    tmp_path,
):
    output_path = book_dir / "output" / "interior.pdf"

    with (
        patch("book_builder.pdf_builder.register_fonts"),
        patch("book_builder.pdf_builder.Canvas") as mock_canvas,
    ):
        with pytest.raises(
            ValueError,
            match="Missing copyright page content",
        ):
            build_interior(
                book_dir,
                tmp_path / "fonts",
                output_path,
            )

    mock_canvas.assert_not_called()

    assert not output_path.exists()


def test_build_interior_without_title_illustration(
    book_with_copyright,
    tmp_path,
):
    book_dir = book_with_copyright

    metadata_path = book_dir / "metadata" / "metadata.txt"

    text = metadata_path.read_text(encoding="utf-8")

    text = text.replace(
        "Title Illustration: TitleIllustration.png",
        "Title Illustration: None",
    )

    metadata_path.write_text(text, encoding="utf-8")

    output_path = book_dir / "output" / "interior.pdf"

    with (
        patch("book_builder.pdf_builder.register_fonts"),
        patch("book_builder.pdf_builder.Canvas"),
        patch("book_builder.pdf_builder.draw_title_page") as mock_draw_title,
        patch("book_builder.pdf_builder.draw_copyright_page"),
        patch("book_builder.pdf_builder.draw_story_page"),
    ):
        result = build_interior(
            book_dir,
            tmp_path / "fonts",
            output_path,
        )

    assert result == output_path

    mock_draw_title.assert_called_once()

    assert mock_draw_title.call_args.args[3] is None


def test_generate_real_interior(
    book_with_copyright,
    tmp_path,
    builtin_pdf_fonts,
):
    book_dir = book_with_copyright
    output_path = book_dir / "output" / "interior.pdf"

    result = build_interior(
        book_dir,
        tmp_path / "fonts",
        output_path,
    )

    assert result == output_path
    assert output_path.is_file()
    assert output_path.stat().st_size > 0

    reader = PdfReader(output_path)

    assert len(reader.pages) == 8

    assert reader.metadata.title == "The Enchanted Forest"
    assert reader.metadata.author == "Example Author"

    for page in reader.pages:
        assert float(page.mediabox.width) == 612
        assert float(page.mediabox.height) == 792

    title_page = reader.pages[0]
    copyright_page = reader.pages[1]

    title_text = " ".join(title_page.extract_text().split())

    copyright_text = " ".join(copyright_page.extract_text().split())

    assert "The Magical Adventures" in title_text
    assert "The Enchanted Forest" in title_text
    assert "A Story and Colouring Book" in title_text
    assert "Created by Example Author" in title_text

    assert "The Enchanted Forest" in copyright_text
    assert "First edition, 2026" in copyright_text
    assert "Created by Example Author" in copyright_text
    assert "Copyright © 2026 Example Author." in copyright_text
    assert "ISBN: TBD" in copyright_text
    assert "Independently published." in copyright_text

    assert "ISBN:" not in title_text
    assert "Copyright ©" not in title_text
    assert "${" not in copyright_text

    assert len(title_page.images) == 1
    assert len(copyright_page.images) == 0

    expected_story_texts = [
        "Two little cats lived beside an enchanted forest.",
        (
            "“Let's explore the forest!” said one of the cats. "
            "They hurried towards the trees."
        ),
        "At last, they discovered a magical little house.",
    ]

    for page_number, expected_text in enumerate(
        expected_story_texts,
        start=1,
    ):
        story_page = reader.pages[page_number * 2]
        blank_page = reader.pages[page_number * 2 + 1]

        actual_text = " ".join(story_page.extract_text().split())

        assert actual_text == expected_text

        assert len(story_page.images) == 1

        embedded_image = story_page.images[0].image

        assert embedded_image.size == (
            200 + page_number * 10,
            300,
        )

        assert blank_page.extract_text().strip() == ""
        assert len(blank_page.images) == 0


def test_generate_double_sided_interior(
    book_with_copyright,
    tmp_path,
    builtin_pdf_fonts,
):
    book_dir = book_with_copyright

    metadata_path = book_dir / "metadata" / "metadata.txt"

    text = metadata_path.read_text(encoding="utf-8")

    text = text.replace(
        "Illustration Printing: Single-Sided",
        "Illustration Printing: Double-Sided",
    )

    metadata_path.write_text(text, encoding="utf-8")

    output_path = book_dir / "output" / "interior.pdf"

    build_interior(
        book_dir,
        tmp_path / "fonts",
        output_path,
    )

    reader = PdfReader(output_path)

    assert len(reader.pages) == 5

    for page_number, page in enumerate(
        reader.pages[2:],
        start=1,
    ):
        assert page.extract_text().strip()
        assert len(page.images) == 1

        assert page.images[0].image.size == (
            200 + page_number * 10,
            300,
        )


def test_generated_story_page_preserves_line_break(
    book_with_copyright,
    tmp_path,
    builtin_pdf_fonts,
):
    book_dir = book_with_copyright

    manuscript_path = book_dir / "manuscript" / "story.txt"

    text = manuscript_path.read_text(encoding="utf-8")

    text = text.replace(
        "Two little cats lived beside an enchanted forest.",
        "Two little cats\\nlived beside an enchanted forest.",
    )

    manuscript_path.write_text(
        text,
        encoding="utf-8",
    )

    output_path = book_dir / "output" / "interior.pdf"

    build_interior(
        book_dir,
        tmp_path / "fonts",
        output_path,
    )

    reader = PdfReader(output_path)

    story_page = reader.pages[2]

    lines = [
        line.strip() for line in story_page.extract_text().splitlines() if line.strip()
    ]

    assert lines == [
        "Two little cats",
        "lived beside an enchanted forest.",
    ]


@pytest.mark.parametrize(
    ("illustration_printing", "expected_page_count"),
    [
        ("Single-Sided", 8),
        ("Double-Sided", 5),
    ],
)
def test_build_interior_progress_callback(
    book_with_copyright,
    tmp_path,
    builtin_pdf_fonts,
    illustration_printing,
    expected_page_count,
):
    book_dir = book_with_copyright

    metadata_path = book_dir / "metadata" / "metadata.txt"

    text = metadata_path.read_text(encoding="utf-8")

    text = text.replace(
        "Illustration Printing: Single-Sided",
        f"Illustration Printing: {illustration_printing}",
    )

    metadata_path.write_text(text, encoding="utf-8")

    output_path = book_dir / "output" / "interior.pdf"

    completed_pages: list[int] = []

    build_interior(
        book_dir,
        tmp_path / "fonts",
        output_path,
        on_page_complete=completed_pages.append,
    )

    assert completed_pages == list(range(1, expected_page_count + 1))

    reader = PdfReader(output_path)

    assert len(reader.pages) == expected_page_count


def test_progress_callback_after_page_completion(
    book_with_copyright,
    tmp_path,
):
    output_path = book_with_copyright / "output" / "interior.pdf"

    completed_pages: list[int] = []

    with (
        patch("book_builder.pdf_builder.register_fonts"),
        patch("book_builder.pdf_builder.Canvas") as mock_canvas_class,
        patch("book_builder.pdf_builder.draw_title_page"),
        patch("book_builder.pdf_builder.draw_copyright_page"),
        patch("book_builder.pdf_builder.draw_story_page"),
    ):
        canvas = mock_canvas_class.return_value

        def report_progress(page_number: int) -> None:
            assert canvas.showPage.call_count == page_number
            canvas.save.assert_not_called()

            completed_pages.append(page_number)

        build_interior(
            book_with_copyright,
            tmp_path / "fonts",
            output_path,
            on_page_complete=report_progress,
        )

    assert completed_pages == list(range(1, 9))

    canvas.save.assert_called_once_with()


def test_generate_interior_with_meet_the_cats(
    book_with_meet_the_cats,
    tmp_path,
    builtin_pdf_fonts,
):
    book_dir = book_with_meet_the_cats

    output_path = book_dir / "output" / "interior.pdf"

    completed_pages: list[int] = []

    result = build_interior(
        book_dir,
        tmp_path / "fonts",
        output_path,
        on_page_complete=completed_pages.append,
    )

    assert result == output_path

    reader = PdfReader(output_path)

    assert len(reader.pages) == 10

    assert completed_pages == list(range(1, 11))

    meet_the_cats_page = reader.pages[8]
    blank_page = reader.pages[9]

    text = " ".join(meet_the_cats_page.extract_text().split())

    assert "Meet the Real Cats!" in text

    assert ("These are two real Siamese cats who live with Example Author.") in text

    assert ("They inspired this magical adventure.") in text

    assert "Two cats sitting together." in text

    assert "${" not in text

    assert len(meet_the_cats_page.images) == 1

    embedded_photo = meet_the_cats_page.images[0].image

    assert embedded_photo.size == (600, 300)
    assert embedded_photo.mode == "L"

    assert blank_page.extract_text().strip() == ""
    assert len(blank_page.images) == 0

    for page in reader.pages:
        assert float(page.mediabox.width) == 612
        assert float(page.mediabox.height) == 792


def test_generate_double_sided_meet_the_cats(
    book_with_meet_the_cats,
    tmp_path,
    builtin_pdf_fonts,
):
    book_dir = book_with_meet_the_cats

    metadata_path = book_dir / "metadata" / "metadata.txt"

    text = metadata_path.read_text(encoding="utf-8")

    text = text.replace(
        "Illustration Printing: Single-Sided",
        "Illustration Printing: Double-Sided",
    )

    metadata_path.write_text(text, encoding="utf-8")

    output_path = book_dir / "output" / "interior.pdf"

    completed_pages: list[int] = []

    build_interior(
        book_dir,
        tmp_path / "fonts",
        output_path,
        on_page_complete=completed_pages.append,
    )

    reader = PdfReader(output_path)

    assert len(reader.pages) == 6

    assert completed_pages == list(range(1, 7))

    last_page = reader.pages[-1]

    assert "Meet the Real Cats!" in (last_page.extract_text())

    assert len(last_page.images) == 1


def test_generate_meet_the_cats_without_photo(
    book_with_meet_the_cats,
    tmp_path,
    builtin_pdf_fonts,
):
    book_dir = book_with_meet_the_cats

    metadata_path = book_dir / "metadata" / "metadata.txt"

    text = metadata_path.read_text(encoding="utf-8")

    text = text.replace(
        "Meet the Cats Photo: MeetTheCats.png",
        "Meet the Cats Photo: None",
    )

    metadata_path.write_text(text, encoding="utf-8")

    output_path = book_dir / "output" / "interior.pdf"

    build_interior(
        book_dir,
        tmp_path / "fonts",
        output_path,
    )

    reader = PdfReader(output_path)

    assert len(reader.pages) == 10

    meet_the_cats_page = reader.pages[8]

    text = " ".join(meet_the_cats_page.extract_text().split())

    assert "Meet the Real Cats!" in text

    assert ("They inspired this magical adventure.") in text

    assert "Two cats sitting together." not in text

    assert len(meet_the_cats_page.images) == 0


@pytest.fixture
def book_with_activity(book_with_meet_the_cats):
    book_dir = book_with_meet_the_cats

    fixtures_dir = Path(__file__).parent / "fixtures"

    content = (fixtures_dir / "DrawYourOwnAdventure.txt").read_text(encoding="utf-8")

    (book_dir / "backmatter" / "DrawYourOwnAdventure.txt").write_text(
        content,
        encoding="utf-8",
    )

    return book_dir


def test_generate_interior_with_activity(
    book_with_activity,
    tmp_path,
    builtin_pdf_fonts,
):
    book_dir = book_with_activity

    output_path = book_dir / "output" / "interior.pdf"

    completed_pages: list[int] = []

    result = build_interior(
        book_dir,
        tmp_path / "fonts",
        output_path,
        on_page_complete=completed_pages.append,
    )

    assert result == output_path

    reader = PdfReader(output_path)

    assert len(reader.pages) == 12

    assert completed_pages == list(range(1, 13))

    meet_the_cats_page = reader.pages[8]
    activity_page = reader.pages[10]
    blank_page = reader.pages[11]

    assert "Meet the Real Cats!" in (meet_the_cats_page.extract_text())

    text = " ".join(activity_page.extract_text().split())

    assert "Draw Your Own Adventure!" in text

    assert ("Where should the cats go on their next adventure?") in text

    assert ("Draw your own magical world below!") in text

    assert "My adventure is called:" in text

    assert len(activity_page.images) == 0

    assert blank_page.extract_text().strip() == ""
    assert len(blank_page.images) == 0

    for page in reader.pages:
        assert float(page.mediabox.width) == 612
        assert float(page.mediabox.height) == 792


def test_activity_page_contains_vector_graphics(
    book_with_activity,
    tmp_path,
    builtin_pdf_fonts,
):
    book_dir = book_with_activity

    output_path = book_dir / "output" / "interior.pdf"

    build_interior(
        book_dir,
        tmp_path / "fonts",
        output_path,
    )

    reader = PdfReader(output_path)

    activity_page = reader.pages[10]

    contents = activity_page.get_contents()

    assert contents is not None

    operators = [operator for _, operator in contents.operations]

    # Four filled and stroked star paths.
    assert (operators.count(b"B") + operators.count(b"B*")) == 4

    # Rounded rectangle and handwriting line.
    assert operators.count(b"S") >= 2

    assert b"m" in operators
    assert b"l" in operators
    assert b"c" in operators


def test_generate_double_sided_activity(
    book_with_activity,
    tmp_path,
    builtin_pdf_fonts,
):
    book_dir = book_with_activity

    metadata_path = book_dir / "metadata" / "metadata.txt"

    text = metadata_path.read_text(encoding="utf-8")

    text = text.replace(
        "Illustration Printing: Single-Sided",
        "Illustration Printing: Double-Sided",
    )

    metadata_path.write_text(
        text,
        encoding="utf-8",
    )

    output_path = book_dir / "output" / "interior.pdf"

    completed_pages: list[int] = []

    build_interior(
        book_dir,
        tmp_path / "fonts",
        output_path,
        on_page_complete=completed_pages.append,
    )

    reader = PdfReader(output_path)

    assert len(reader.pages) == 7

    assert completed_pages == list(range(1, 8))

    assert "Meet the Real Cats!" in (reader.pages[5].extract_text())

    assert "Draw Your Own Adventure!" in (reader.pages[6].extract_text())


def test_generate_activity_without_meet_the_cats(
    book_with_activity,
    tmp_path,
    builtin_pdf_fonts,
):
    book_dir = book_with_activity

    (book_dir / "backmatter" / "MeetTheCats.txt").unlink()

    output_path = book_dir / "output" / "interior.pdf"

    build_interior(
        book_dir,
        tmp_path / "fonts",
        output_path,
    )

    reader = PdfReader(output_path)

    assert len(reader.pages) == 10

    assert "Draw Your Own Adventure!" in (reader.pages[8].extract_text())

    assert reader.pages[9].extract_text().strip() == ""
    assert len(reader.pages[9].images) == 0


@pytest.mark.real_validation
def test_invalid_book_prevents_pdf_generation(
    valid_interior,
):
    book_dir, fonts_dir = valid_interior

    missing_illustration = book_dir / "illustrations" / "Image02.png"
    missing_illustration.unlink()

    output_path = book_dir / "output" / "interior.pdf"

    completed_pages = []

    with pytest.raises(BookValidationError) as exc_info:
        build_interior(
            book_dir=book_dir,
            fonts_dir=fonts_dir,
            output_path=output_path,
            on_page_complete=completed_pages.append,
        )

    result = exc_info.value.result

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.warnings == []

    assert result.errors[0].message == (
        f"Missing story illustration: {missing_illustration}"
    )

    assert not output_path.exists()
    assert not output_path.parent.exists()
    assert completed_pages == []


@pytest.mark.real_validation
def test_invalid_book_preserves_existing_output(
    valid_interior,
):
    book_dir, fonts_dir = valid_interior

    output_path = book_dir / "output" / "interior.pdf"
    output_path.parent.mkdir(parents=True)

    original_content = b"Existing interior PDF content"
    output_path.write_bytes(original_content)

    (book_dir / "illustrations" / "Image01.png").unlink()

    with pytest.raises(BookValidationError):
        build_interior(
            book_dir=book_dir,
            fonts_dir=fonts_dir,
            output_path=output_path,
        )

    assert output_path.is_file()
    assert output_path.read_bytes() == original_content


@pytest.mark.real_validation
def test_validated_book_generates_interior(
    valid_interior,
    builtin_pdf_fonts,
):
    book_dir, fonts_dir = valid_interior

    output_path = book_dir / "output" / "interior.pdf"
    completed_pages = []

    result = build_interior(
        book_dir=book_dir,
        fonts_dir=fonts_dir,
        output_path=output_path,
        on_page_complete=completed_pages.append,
    )

    assert result == output_path
    assert output_path.is_file()

    reader = PdfReader(str(output_path))

    assert len(reader.pages) == 8
    assert completed_pages == list(range(1, 9))


@pytest.mark.real_validation
def test_validated_book_with_warnings_generates_interior(
    valid_interior,
    builtin_pdf_fonts,
):
    book_dir, fonts_dir = valid_interior

    metadata_path = book_dir / "metadata" / "metadata.txt"
    metadata_text = metadata_path.read_text(encoding="utf-8")

    metadata_text = metadata_text.replace(
        "ISBN: 9781234567897",
        "ISBN: TBD",
    )

    metadata_path.write_text(
        metadata_text,
        encoding="utf-8",
    )

    output_path = book_dir / "output" / "interior.pdf"

    result = build_interior(
        book_dir=book_dir,
        fonts_dir=fonts_dir,
        output_path=output_path,
    )

    assert result == output_path
    assert output_path.is_file()

    reader = PdfReader(str(output_path))

    assert len(reader.pages) == 8


@pytest.mark.parametrize(
    ("printing", "expected_pages", "total_pages"),
    [
        ("Single-Sided", [1, 3, 5, 7, 9], 12),
        ("Double-Sided", [1, 3, 4, 5, 6], 7),
    ],
)
def test_build_interior_image_diagnostics(
    book_with_activity,
    tmp_path,
    builtin_pdf_fonts,
    printing,
    expected_pages,
    total_pages,
):
    book_dir = book_with_activity

    metadata_path = book_dir / "metadata" / "metadata.txt"

    text = metadata_path.read_text(encoding="utf-8")

    text = text.replace(
        "Illustration Printing: Single-Sided",
        f"Illustration Printing: {printing}",
    )

    metadata_path.write_text(text, encoding="utf-8")

    output_path = book_dir / "output" / "interior.pdf"

    diagnostics: list[ArtworkDiagnostic] = []
    completed_pages: list[int] = []

    build_interior(
        book_dir,
        tmp_path / "fonts",
        output_path,
        on_page_complete=completed_pages.append,
        on_image_placed=diagnostics.append,
    )

    reader = PdfReader(output_path)

    assert len(reader.pages) == total_pages
    assert completed_pages == list(range(1, total_pages + 1))

    assert len(diagnostics) == 5

    assert [diagnostic.page_number for diagnostic in diagnostics] == expected_pages

    expected_paths = [
        book_dir / "frontmatter" / "TitleIllustration.png",
        book_dir / "illustrations" / "Image01.png",
        book_dir / "illustrations" / "Image02.png",
        book_dir / "illustrations" / "Image03.png",
        book_dir / "backmatter" / "MeetTheCats.png",
    ]

    assert [diagnostic.path for diagnostic in diagnostics] == expected_paths

    expected_dimensions = [
        (200, 300),
        (210, 300),
        (220, 300),
        (230, 300),
        (600, 300),
    ]

    for diagnostic, dimensions in zip(
        diagnostics,
        expected_dimensions,
        strict=True,
    ):
        assert isinstance(diagnostic, ImageDiagnostic)

        assert (diagnostic.pixel_width, diagnostic.pixel_height) == dimensions

        page = reader.pages[diagnostic.page_number - 1]

        assert len(page.images) == 1

        assert page.images[0].image.size == (
            diagnostic.pixel_width,
            diagnostic.pixel_height,
        )

        placement = diagnostic.placement

        assert placement.width > 0
        assert placement.height > 0

        assert placement.x >= 36 - 1e-6
        assert placement.y >= 36 - 1e-6

        assert placement.x + placement.width <= 576 + 1e-6
        assert placement.y + placement.height <= 756 + 1e-6

        assert diagnostic.resolution.horizontal_ppi == pytest.approx(
            diagnostic.pixel_width / (placement.width / 72)
        )

        assert diagnostic.resolution.vertical_ppi == pytest.approx(
            diagnostic.pixel_height / (placement.height / 72)
        )

    actual_image_pages = [
        page_number
        for page_number, page in enumerate(reader.pages, start=1)
        if len(page.images) > 0
    ]

    assert actual_image_pages == expected_pages


@pytest.mark.parametrize(
    ("has_title_illustration", "has_photo", "expected_pages"),
    [
        (False, True, [3, 5, 7, 9]),
        (True, False, [1, 3, 5, 7]),
        (False, False, [3, 5, 7]),
    ],
)
def test_build_interior_diagnostics_without_optional_images(
    book_with_meet_the_cats,
    tmp_path,
    builtin_pdf_fonts,
    has_title_illustration,
    has_photo,
    expected_pages,
):
    book_dir = book_with_meet_the_cats

    metadata_path = book_dir / "metadata" / "metadata.txt"

    text = metadata_path.read_text(encoding="utf-8")

    if not has_title_illustration:
        text = text.replace(
            "Title Illustration: TitleIllustration.png",
            "Title Illustration: None",
        )

    if not has_photo:
        text = text.replace(
            "Meet the Cats Photo: MeetTheCats.png",
            "Meet the Cats Photo: None",
        )

    metadata_path.write_text(text, encoding="utf-8")

    output_path = book_dir / "output" / "interior.pdf"

    diagnostics: list[ArtworkDiagnostic] = []

    build_interior(
        book_dir,
        tmp_path / "fonts",
        output_path,
        on_image_placed=diagnostics.append,
    )

    assert [diagnostic.page_number for diagnostic in diagnostics] == expected_pages

    reader = PdfReader(output_path)

    assert len(reader.pages) == 10

    assert [
        page_number
        for page_number, page in enumerate(reader.pages, start=1)
        if len(page.images) > 0
    ] == expected_pages


def test_build_interior_without_image_diagnostic_callback(
    book_with_meet_the_cats,
    tmp_path,
    builtin_pdf_fonts,
):
    book_dir = book_with_meet_the_cats

    output_path = book_dir / "output" / "interior.pdf"

    with patch(
        "book_builder.pdf_builder.create_artwork_diagnostic"
    ) as mock_create_diagnostic:
        result = build_interior(
            book_dir,
            tmp_path / "fonts",
            output_path,
        )

    mock_create_diagnostic.assert_not_called()

    assert result == output_path
    assert output_path.is_file()

    reader = PdfReader(output_path)

    assert len(reader.pages) == 10


@pytest.mark.real_validation
def test_generate_interior_with_custom_illustration_directory(
    valid_interior,
    builtin_pdf_fonts,
):
    book_dir, fonts_dir = valid_interior

    metadata_path = book_dir / "metadata" / "metadata.txt"

    text = metadata_path.read_text(encoding="utf-8")

    text += "\nIllustration Directory: artwork/story\nIllustration Format: PNG\n"

    metadata_path.write_text(text, encoding="utf-8")

    original_dir = book_dir / "illustrations"
    custom_dir = book_dir / "artwork" / "story"

    custom_dir.parent.mkdir(parents=True)

    original_dir.rename(custom_dir)

    assert not original_dir.exists()

    output_path = book_dir / "output" / "interior.pdf"

    diagnostics: list[ArtworkDiagnostic] = []

    result = build_interior(
        book_dir,
        fonts_dir,
        output_path,
        on_image_placed=diagnostics.append,
    )

    assert result == output_path
    assert output_path.is_file()

    reader = PdfReader(output_path)

    assert len(reader.pages) == 8

    assert len(diagnostics) == 4

    assert diagnostics[0].path == (book_dir / "frontmatter" / "TitleIllustration.png")

    for page_number in range(1, 4):
        expected_path = custom_dir / f"Image{page_number:02d}.png"

        diagnostic = diagnostics[page_number]

        assert diagnostic.path == expected_path
        assert diagnostic.page_number == page_number * 2 + 1

        page = reader.pages[page_number * 2]

        assert len(page.images) == 1

        assert page.images[0].image.size == (
            200 + page_number * 10,
            300,
        )


@pytest.mark.parametrize(
    ("single_sided", "expected_pages", "total_pages"),
    [
        (True, [1, 3, 5, 7, 9], 10),
        (False, [1, 3, 4, 5, 6], 6),
    ],
)
@pytest.mark.real_validation
def test_build_interior_with_svg_diagnostics(
    book_with_svg_illustrations,
    tmp_path,
    builtin_pdf_fonts,
    single_sided,
    expected_pages,
    total_pages,
):
    book_dir = book_with_svg_illustrations

    metadata_path = book_dir / "metadata" / "metadata.txt"

    text = metadata_path.read_text(encoding="utf-8")

    if not single_sided:
        text = text.replace(
            "Illustration Printing: Single-Sided",
            "Illustration Printing: Double-Sided",
        )

        text = text.replace(
            "Total Page Count: 10",
            "Total Page Count: 6",
        )

    metadata_path.write_text(text, encoding="utf-8")

    fonts_dir = tmp_path / "fonts"
    family_dir = fonts_dir / "Nunito"
    family_dir.mkdir(parents=True)

    for variant in FONT_VARIANTS:
        (family_dir / f"Nunito-{variant}.ttf").touch()

    output_path = book_dir / "output" / "vector_interior.pdf"

    diagnostics: list[ArtworkDiagnostic] = []
    completed_pages: list[int] = []

    result = build_interior(
        book_dir,
        fonts_dir,
        output_path,
        on_page_complete=completed_pages.append,
        on_image_placed=diagnostics.append,
    )

    assert result == output_path
    assert output_path.is_file()

    assert completed_pages == list(range(1, total_pages + 1))

    assert [diagnostic.page_number for diagnostic in diagnostics] == expected_pages

    expected_paths = [
        book_dir / "frontmatter" / "TitleIllustration.svg",
        book_dir / "illustrations_vector" / "Image01.svg",
        book_dir / "illustrations_vector" / "Image02.svg",
        book_dir / "illustrations_vector" / "Image03.svg",
        book_dir / "backmatter" / "MeetTheCats.png",
    ]

    assert [diagnostic.path for diagnostic in diagnostics] == expected_paths

    reader = PdfReader(output_path)

    assert len(reader.pages) == total_pages

    for diagnostic in diagnostics[:-1]:
        assert isinstance(diagnostic, SvgDiagnostic)

        assert diagnostic.contains_image_elements is False

        assert diagnostic.printed_width > 0
        assert diagnostic.printed_height > 0

        page = reader.pages[diagnostic.page_number - 1]

        assert len(page.images) == 0

        content = page.get_contents()

        assert content is not None

        operators = [operator for _, operator in content.operations]

        assert b"c" in operators
        assert b"S" in operators

    photo_diagnostic = diagnostics[-1]

    assert isinstance(photo_diagnostic, ImageDiagnostic)

    assert photo_diagnostic.pixel_width == 600
    assert photo_diagnostic.pixel_height == 300

    assert photo_diagnostic.resolution.minimum_ppi > 0

    photo_page = reader.pages[photo_diagnostic.page_number - 1]

    assert len(photo_page.images) == 1

    assert photo_page.images[0].image.size == (600, 300)

    assert photo_page.images[0].image.mode == "L"

    actual_raster_pages = [
        page_number
        for page_number, page in enumerate(reader.pages, start=1)
        if len(page.images) > 0
    ]

    assert actual_raster_pages == [expected_pages[-1]]

    if single_sided:
        for page_number in [4, 6, 8, 10]:
            page = reader.pages[page_number - 1]

            assert not page.extract_text().strip()
            assert len(page.images) == 0


def test_build_interior_delegates_to_renderer(
    book_with_copyright,
    tmp_path,
):
    book_dir = book_with_copyright
    fonts_dir = tmp_path / "fonts"
    output_path = book_dir / "output" / "interior.pdf"

    book = load_book(book_dir)

    completed_pages = []
    artwork_diagnostics = []

    page_callback = completed_pages.append
    image_callback = artwork_diagnostics.append

    with (
        patch(
            "book_builder.pdf_builder.load_book",
            return_value=book,
        ) as mock_load,
        patch(
            "book_builder.pdf_builder.validate_book",
            return_value=ValidationResult(),
        ) as mock_validate,
        patch(
            "book_builder.pdf_builder.render_interior",
            return_value=output_path,
        ) as mock_render,
    ):
        result = build_interior(
            book_dir,
            fonts_dir,
            output_path,
            on_page_complete=page_callback,
            on_image_placed=image_callback,
        )

    assert result == output_path

    mock_load.assert_called_once_with(book_dir)

    mock_validate.assert_called_once_with(
        book=book,
        book_dir=book_dir,
        fonts_dir=fonts_dir,
    )

    mock_render.assert_called_once_with(
        book=book,
        book_dir=book_dir,
        fonts_dir=fonts_dir,
        output_path=output_path,
        on_page_complete=page_callback,
        on_image_placed=image_callback,
    )


def test_render_interior_does_not_reload_or_revalidate_book(
    valid_interior,
    builtin_pdf_fonts,
):
    book_dir, fonts_dir = valid_interior
    book = load_book(book_dir)

    output_path = book_dir / "output" / "interior.pdf"

    completed_pages = []
    artwork_diagnostics = []

    with (
        patch("book_builder.pdf_builder.load_book") as mock_load,
        patch("book_builder.pdf_builder.validate_book") as mock_validate,
    ):
        result = render_interior(
            book=book,
            book_dir=book_dir,
            fonts_dir=fonts_dir,
            output_path=output_path,
            on_page_complete=completed_pages.append,
            on_image_placed=artwork_diagnostics.append,
        )

    assert result == output_path
    assert output_path.is_file()

    reader = PdfReader(output_path)

    assert len(reader.pages) == 8
    assert completed_pages == list(range(1, 9))

    assert len(artwork_diagnostics) == 4

    assert [diagnostic.page_number for diagnostic in artwork_diagnostics] == [
        1,
        3,
        5,
        7,
    ]

    mock_load.assert_not_called()
    mock_validate.assert_not_called()
