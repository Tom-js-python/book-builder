from unittest.mock import Mock, patch

import pytest
from PIL import Image
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

from book_builder.illustration_rendering import (
    draw_illustration,
    draw_raster_illustration,
    draw_svg_illustration,
)
from book_builder.image_processing import ImagePlacement


@pytest.fixture
def raster_path(tmp_path):
    path = tmp_path / "illustration.png"

    with Image.new("RGB", (200, 100), "white") as image:
        image.save(path)

    return path


@pytest.fixture
def svg_path(tmp_path):
    path = tmp_path / "illustration.svg"

    path.write_text(
        """
<svg xmlns="http://www.w3.org/2000/svg"
     width="200pt"
     height="100pt"
     viewBox="0 0 200 100">
    <rect x="10" y="10" width="180" height="80"
          fill="none" stroke="black" stroke-width="2"/>
    <circle cx="100" cy="50" r="25"
            fill="none" stroke="black" stroke-width="2"/>
</svg>
""".strip(),
        encoding="utf-8",
    )

    return path


@pytest.fixture
def canvas():
    return Mock()


def test_draw_raster_illustration(canvas, raster_path):
    placement = draw_raster_illustration(
        canvas=canvas,
        path=raster_path,
        box_x=36,
        box_y=36,
        box_width=400,
        box_height=400,
    )

    assert placement == ImagePlacement(
        x=36,
        y=136,
        width=400,
        height=200,
    )

    canvas.drawImage.assert_called_once_with(
        str(raster_path),
        36,
        136,
        width=400,
        height=200,
        mask="auto",
    )


def test_draw_svg_illustration(canvas, svg_path):
    drawing = Mock()
    drawing.width = 200
    drawing.height = 100

    with (
        patch(
            "book_builder.illustration_rendering.svg2rlg",
            return_value=drawing,
        ) as mock_load,
        patch("book_builder.illustration_rendering.renderPDF.draw") as mock_draw,
    ):
        placement = draw_svg_illustration(
            canvas=canvas,
            path=svg_path,
            box_x=36,
            box_y=36,
            box_width=400,
            box_height=400,
        )

    assert placement == ImagePlacement(
        x=36,
        y=136,
        width=400,
        height=200,
    )

    mock_load.assert_called_once_with(str(svg_path))

    drawing.scale.assert_called_once_with(2, 2)

    mock_draw.assert_called_once_with(
        drawing,
        canvas,
        x=36,
        y=136,
    )

    canvas.drawImage.assert_not_called()


def test_draw_svg_with_fractional_dimensions(canvas, svg_path):
    drawing = Mock()
    drawing.width = 150.5
    drawing.height = 200.5

    with (
        patch(
            "book_builder.illustration_rendering.svg2rlg",
            return_value=drawing,
        ),
        patch("book_builder.illustration_rendering.renderPDF.draw") as mock_draw,
    ):
        placement = draw_svg_illustration(
            canvas=canvas,
            path=svg_path,
            box_x=36,
            box_y=72,
            box_width=400,
            box_height=401,
        )

    assert placement == ImagePlacement(
        x=85.5,
        y=72,
        width=301,
        height=401,
    )

    drawing.scale.assert_called_once_with(2, 2)

    mock_draw.assert_called_once_with(
        drawing,
        canvas,
        x=85.5,
        y=72,
    )


def test_draw_missing_svg_illustration(canvas, tmp_path):
    path = tmp_path / "missing.svg"

    with patch("book_builder.illustration_rendering.svg2rlg") as mock_load:
        with pytest.raises(
            FileNotFoundError,
            match="SVG illustration not found",
        ):
            draw_svg_illustration(
                canvas=canvas,
                path=path,
                box_x=0,
                box_y=0,
                box_width=400,
                box_height=400,
            )

    mock_load.assert_not_called()


def test_draw_unloadable_svg_illustration(canvas, svg_path):
    with (
        patch(
            "book_builder.illustration_rendering.svg2rlg",
            return_value=None,
        ),
        patch("book_builder.illustration_rendering.renderPDF.draw") as mock_draw,
    ):
        with pytest.raises(
            ValueError,
            match="Unable to load SVG illustration",
        ):
            draw_svg_illustration(
                canvas=canvas,
                path=svg_path,
                box_x=0,
                box_y=0,
                box_width=400,
                box_height=400,
            )

    mock_draw.assert_not_called()


@pytest.mark.parametrize(
    ("width", "height"),
    [
        (0, 100),
        (100, 0),
        (-100, 100),
        (100, -100),
    ],
)
def test_draw_svg_with_invalid_dimensions(
    canvas,
    svg_path,
    width,
    height,
):
    drawing = Mock()
    drawing.width = width
    drawing.height = height

    with (
        patch(
            "book_builder.illustration_rendering.svg2rlg",
            return_value=drawing,
        ),
        patch("book_builder.illustration_rendering.renderPDF.draw") as mock_draw,
    ):
        with pytest.raises(
            ValueError,
            match="Image dimensions must be positive",
        ):
            draw_svg_illustration(
                canvas=canvas,
                path=svg_path,
                box_x=0,
                box_y=0,
                box_width=400,
                box_height=400,
            )

    drawing.scale.assert_not_called()
    mock_draw.assert_not_called()


@pytest.mark.parametrize(
    ("filename", "renderer"),
    [
        ("Image01.png", "raster"),
        ("Image01.PNG", "raster"),
        ("Image01.svg", "svg"),
        ("Image01.SVG", "svg"),
        ("Image01.Svg", "svg"),
    ],
)
def test_draw_illustration_selects_renderer(
    canvas,
    tmp_path,
    filename,
    renderer,
):
    path = tmp_path / filename

    placement = ImagePlacement(
        x=36,
        y=136,
        width=400,
        height=200,
    )

    with (
        patch(
            "book_builder.illustration_rendering.draw_raster_illustration",
            return_value=placement,
        ) as mock_raster,
        patch(
            "book_builder.illustration_rendering.draw_svg_illustration",
            return_value=placement,
        ) as mock_svg,
    ):
        result = draw_illustration(
            canvas=canvas,
            path=path,
            box_x=36,
            box_y=36,
            box_width=400,
            box_height=400,
        )

    assert result == placement

    if renderer == "svg":
        selected = mock_svg
        unselected = mock_raster
    else:
        selected = mock_raster
        unselected = mock_svg

    selected.assert_called_once_with(
        canvas=canvas,
        path=path,
        box_x=36,
        box_y=36,
        box_width=400,
        box_height=400,
    )

    unselected.assert_not_called()


def test_render_real_raster_illustration(tmp_path, raster_path):
    output_path = tmp_path / "raster.pdf"

    canvas = Canvas(
        str(output_path),
        pagesize=(612, 792),
    )

    placement = draw_illustration(
        canvas=canvas,
        path=raster_path,
        box_x=36,
        box_y=36,
        box_width=400,
        box_height=400,
    )

    canvas.showPage()
    canvas.save()

    assert placement == ImagePlacement(
        x=36,
        y=136,
        width=400,
        height=200,
    )

    reader = PdfReader(output_path)

    assert len(reader.pages) == 1

    page = reader.pages[0]

    assert len(page.images) == 1
    assert page.images[0].image.size == (200, 100)


def test_render_real_svg_illustration(tmp_path, svg_path):
    output_path = tmp_path / "vector.pdf"

    canvas = Canvas(
        str(output_path),
        pagesize=(612, 792),
    )

    placement = draw_illustration(
        canvas=canvas,
        path=svg_path,
        box_x=36,
        box_y=36,
        box_width=400,
        box_height=400,
    )

    canvas.showPage()
    canvas.save()

    assert placement.x == pytest.approx(36)
    assert placement.y == pytest.approx(136)
    assert placement.width == pytest.approx(400)
    assert placement.height == pytest.approx(200)

    reader = PdfReader(output_path)

    assert len(reader.pages) == 1

    page = reader.pages[0]

    assert float(page.mediabox.width) == 612
    assert float(page.mediabox.height) == 792

    assert len(page.images) == 0

    content = page.get_contents()

    assert content is not None

    operators = [operator for _, operator in content.operations]

    assert b"c" in operators
    assert b"S" in operators
