from unittest.mock import patch
from xml.etree.ElementTree import ParseError

import pytest
from book_builder.artwork_diagnostics import (
    create_artwork_diagnostic,
    create_svg_diagnostic,
    svg_contains_image_elements,
)
from PIL import Image

from book_builder.image_processing import (
    ArtworkDiagnostic,
    ImageDiagnostic,
    ImagePlacement,
    SvgDiagnostic,
)


@pytest.fixture
def placement():
    return ImagePlacement(
        x=36,
        y=72,
        width=360,
        height=432,
    )


@pytest.fixture
def svg_path(tmp_path):
    path = tmp_path / "illustration.svg"

    path.write_text(
        """
<svg xmlns="http://www.w3.org/2000/svg"
     width="200" height="100">
    <rect x="10" y="10" width="180" height="80"/>
    <circle cx="100" cy="50" r="25"/>
</svg>
""".strip(),
        encoding="utf-8",
    )

    return path


def test_svg_without_image_elements(svg_path):
    assert svg_contains_image_elements(svg_path) is False


@pytest.mark.parametrize(
    "image_element",
    [
        '<image href="photo.png" width="100" height="100"/>',
        '<image href="data:image/png;base64,AAAA"/>',
        '<image href="another.svg"/>',
        '<g><image href="photo.png"/></g>',
        '<defs><image id="photo" href="photo.png"/></defs>',
    ],
)
def test_svg_with_image_elements(tmp_path, image_element):
    path = tmp_path / "illustration.svg"

    path.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg">{image_element}</svg>',
        encoding="utf-8",
    )

    assert svg_contains_image_elements(path) is True


@pytest.mark.parametrize(
    ("svg_content", "expected"),
    [
        (
            "<svg><rect/></svg>",
            False,
        ),
        (
            '<svg><image href="photo.png"/></svg>',
            True,
        ),
        (
            '<s:svg xmlns:s="http://www.w3.org/2000/svg">'
            '<s:image href="photo.png"/>'
            "</s:svg>",
            True,
        ),
        (
            '<svg xmlns="http://www.w3.org/2000/svg" '
            'xmlns:xlink="http://www.w3.org/1999/xlink">'
            '<image xlink:href="photo.png"/>'
            "</svg>",
            True,
        ),
    ],
)
def test_svg_image_element_namespaces(
    tmp_path,
    svg_content,
    expected,
):
    path = tmp_path / "illustration.svg"

    path.write_text(svg_content, encoding="utf-8")

    assert svg_contains_image_elements(path) is expected


def test_svg_inspection_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        svg_contains_image_elements(tmp_path / "missing.svg")


def test_svg_inspection_malformed_xml(tmp_path):
    path = tmp_path / "invalid.svg"

    path.write_text("<svg><rect>", encoding="utf-8")

    with pytest.raises(ParseError):
        svg_contains_image_elements(path)


def test_svg_inspection_invalid_root(tmp_path):
    path = tmp_path / "invalid.svg"

    path.write_text("<document/>", encoding="utf-8")

    with pytest.raises(
        ValueError,
        match="File does not contain an SVG root element",
    ):
        svg_contains_image_elements(path)


def test_create_svg_diagnostic(svg_path, placement):
    diagnostic = create_svg_diagnostic(
        path=svg_path,
        page_number=3,
        placement=placement,
    )

    assert isinstance(diagnostic, SvgDiagnostic)
    assert isinstance(diagnostic, ArtworkDiagnostic)

    assert diagnostic.path == svg_path
    assert diagnostic.page_number == 3
    assert diagnostic.placement == placement

    assert diagnostic.contains_image_elements is False

    assert diagnostic.printed_width == pytest.approx(5)
    assert diagnostic.printed_height == pytest.approx(6)


def test_create_svg_diagnostic_with_image_element(
    tmp_path,
    placement,
):
    path = tmp_path / "illustration.svg"

    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"><image href="photo.png"/></svg>',
        encoding="utf-8",
    )

    diagnostic = create_svg_diagnostic(
        path=path,
        page_number=5,
        placement=placement,
    )

    assert diagnostic.contains_image_elements is True


@pytest.mark.parametrize("page_number", [0, -1])
def test_create_svg_diagnostic_invalid_page_number(
    svg_path,
    placement,
    page_number,
):
    with pytest.raises(
        ValueError,
        match="Page number must be positive",
    ):
        create_svg_diagnostic(
            path=svg_path,
            page_number=page_number,
            placement=placement,
        )


@pytest.mark.parametrize(
    ("width", "height"),
    [
        (0, 432),
        (-360, 432),
        (360, 0),
        (360, -432),
    ],
)
def test_create_svg_diagnostic_invalid_placement(
    svg_path,
    width,
    height,
):
    placement = ImagePlacement(
        x=36,
        y=72,
        width=width,
        height=height,
    )

    with pytest.raises(
        ValueError,
        match="Placement dimensions must be positive",
    ):
        create_svg_diagnostic(
            path=svg_path,
            page_number=3,
            placement=placement,
        )


@pytest.mark.parametrize(
    ("filename", "diagnostic_type"),
    [
        ("Image01.png", "raster"),
        ("Image01.PNG", "raster"),
        ("Image01.svg", "svg"),
        ("Image01.SVG", "svg"),
        ("Image01.Svg", "svg"),
    ],
)
def test_create_artwork_diagnostic_selects_type(
    tmp_path,
    placement,
    filename,
    diagnostic_type,
):
    path = tmp_path / filename

    with (
        patch(
            "book_builder.artwork_diagnostics.create_image_diagnostic"
        ) as mock_raster,
        patch("book_builder.artwork_diagnostics.create_svg_diagnostic") as mock_svg,
    ):
        result = create_artwork_diagnostic(
            path=path,
            page_number=3,
            placement=placement,
        )

    if diagnostic_type == "svg":
        selected = mock_svg
        unselected = mock_raster
    else:
        selected = mock_raster
        unselected = mock_svg

    selected.assert_called_once_with(
        path=path,
        page_number=3,
        placement=placement,
    )

    unselected.assert_not_called()

    assert result is selected.return_value


def test_create_real_raster_artwork_diagnostic(
    tmp_path,
    placement,
):
    path = tmp_path / "illustration.png"

    with Image.new("RGB", (1500, 1800), "white") as image:
        image.save(path)

    diagnostic = create_artwork_diagnostic(
        path=path,
        page_number=3,
        placement=placement,
    )

    assert isinstance(diagnostic, ImageDiagnostic)

    assert diagnostic.pixel_width == 1500
    assert diagnostic.pixel_height == 1800
    assert diagnostic.resolution.minimum_ppi == pytest.approx(300)


def test_create_real_svg_artwork_diagnostic(
    svg_path,
    placement,
):
    diagnostic = create_artwork_diagnostic(
        path=svg_path,
        page_number=5,
        placement=placement,
    )

    assert isinstance(diagnostic, SvgDiagnostic)

    assert diagnostic.page_number == 5
    assert diagnostic.contains_image_elements is False
