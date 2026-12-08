from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image
from pypdf import PdfReader
from reportlab.lib.styles import ParagraphStyle

from book_builder.geometry import PageGeometry
from book_builder.pdf_builder import build_title_page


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

    metadata_dir.mkdir()
    manuscript_dir.mkdir()
    frontmatter_dir.mkdir()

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

    return tmp_path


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


def test_generate_real_title_page(book_dir, tmp_path):
    output_path = book_dir / "output" / "title_page.pdf"

    font_mapping = {
        "Nunito-Regular": "Helvetica",
        "Nunito-SemiBold": "Helvetica-Bold",
        "Nunito-ExtraBold": "Helvetica-Bold",
    }

    def create_test_style(*args, **kwargs):
        font_name = kwargs["fontName"]
        kwargs["fontName"] = font_mapping[font_name]

        return ParagraphStyle(*args, **kwargs)

    with (
        patch("book_builder.pdf_builder.register_fonts"),
        patch(
            "book_builder.page_layouts.ParagraphStyle",
            side_effect=create_test_style,
        ),
    ):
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
):
    metadata_path = book_dir / "metadata" / "metadata.txt"

    text = metadata_path.read_text(encoding="utf-8")

    text += "\nTitle Page Title: The Enchanted\\nForest\n"

    metadata_path.write_text(text, encoding="utf-8")

    output_path = book_dir / "output" / "title_page.pdf"

    font_mapping = {
        "Nunito-Regular": "Helvetica",
        "Nunito-SemiBold": "Helvetica-Bold",
        "Nunito-ExtraBold": "Helvetica-Bold",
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
