import pytest
from PIL import Image, UnidentifiedImageError

from book_builder.image_processing import (
    ImagePlacement,
    calculate_image_placement,
    fit_image,
    get_image_dimensions,
)


def test_fit_portrait_image():
    placement = fit_image(
        image_width=100,
        image_height=200,
        box_x=0,
        box_y=0,
        box_width=300,
        box_height=300,
    )

    assert placement == ImagePlacement(
        x=75,
        y=0,
        width=150,
        height=300,
    )


def test_fit_landscape_image():
    placement = fit_image(
        image_width=200,
        image_height=100,
        box_x=0,
        box_y=0,
        box_width=300,
        box_height=300,
    )

    assert placement == ImagePlacement(
        x=0,
        y=75,
        width=300,
        height=150,
    )


def test_fit_matching_aspect_ratio():
    placement = fit_image(
        image_width=200,
        image_height=100,
        box_x=0,
        box_y=0,
        box_width=400,
        box_height=200,
    )

    assert placement == ImagePlacement(
        x=0,
        y=0,
        width=400,
        height=200,
    )


def test_fit_image_with_box_offset():
    placement = fit_image(
        image_width=100,
        image_height=200,
        box_x=36,
        box_y=72,
        box_width=300,
        box_height=300,
    )

    assert placement == ImagePlacement(
        x=111,
        y=72,
        width=150,
        height=300,
    )


@pytest.mark.parametrize(
    ("width", "height"),
    [(0, 100), (100, 0), (-100, 100), (100, -100)],
)
def test_invalid_image_dimensions(width, height):
    with pytest.raises(
        ValueError,
        match="Image dimensions must be positive",
    ):
        fit_image(width, height, 0, 0, 300, 300)


@pytest.mark.parametrize(
    ("width", "height"),
    [(0, 300), (300, 0), (-300, 300), (300, -300)],
)
def test_invalid_box_dimensions(width, height):
    with pytest.raises(
        ValueError,
        match="Box dimensions must be positive",
    ):
        fit_image(100, 100, 0, 0, width, height)


@pytest.fixture
def image_path(tmp_path):
    path = tmp_path / "example.png"

    with Image.new("RGB", (200, 100), "white") as image:
        image.save(path)

    return path


def test_get_image_dimensions(image_path):
    assert get_image_dimensions(image_path) == (200, 100)


def test_missing_image(tmp_path):
    with pytest.raises(FileNotFoundError):
        get_image_dimensions(tmp_path / "missing.png")


def test_invalid_image(tmp_path):
    path = tmp_path / "invalid.png"
    path.write_text("Not an image.", encoding="utf-8")

    with pytest.raises(UnidentifiedImageError):
        get_image_dimensions(path)


def test_calculate_image_placement(image_path):
    placement = calculate_image_placement(
        path=image_path,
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
