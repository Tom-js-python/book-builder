import pytest
from PIL import Image, UnidentifiedImageError

from book_builder.image_processing import (
    ImagePlacement,
    calculate_image_placement,
    fit_image,
    get_image_dimensions,
    prepare_grayscale_image,
)


@pytest.fixture
def colour_photo(tmp_path):
    photo_path = tmp_path / "photo.png"

    with Image.new("RGB", (3, 1)) as image:
        image.putdata(
            [
                (40, 40, 40),
                (100, 100, 100),
                (160, 160, 160),
            ]
        )

        image.save(photo_path)

    return photo_path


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


def test_prepare_grayscale_image(colour_photo):
    image = prepare_grayscale_image(colour_photo)

    assert image.mode == "L"
    assert image.size == (3, 1)

    assert image.getpixel((0, 0)) == 40
    assert image.getpixel((1, 0)) == 100
    assert image.getpixel((2, 0)) == 160


def test_prepare_grayscale_image_colour_conversion(
    tmp_path,
):
    photo_path = tmp_path / "colours.png"

    with Image.new("RGB", (3, 1)) as image:
        image.putdata(
            [
                (255, 0, 0),
                (0, 255, 0),
                (0, 0, 255),
            ]
        )

        image.save(photo_path)

    result = prepare_grayscale_image(photo_path)

    assert result.mode == "L"

    assert result.getpixel((0, 0)) == 76
    assert result.getpixel((1, 0)) == 150
    assert result.getpixel((2, 0)) == 29


def test_prepare_grayscale_image_brightness(colour_photo):
    image = prepare_grayscale_image(
        colour_photo,
        brightness=1.2,
    )

    assert image.getpixel((0, 0)) == 48
    assert image.getpixel((1, 0)) == 120
    assert image.getpixel((2, 0)) == 192


def test_prepare_grayscale_image_contrast(colour_photo):
    image = prepare_grayscale_image(
        colour_photo,
        contrast=0.5,
    )

    assert image.getpixel((0, 0)) == 70
    assert image.getpixel((1, 0)) == 100
    assert image.getpixel((2, 0)) == 130


def test_prepare_grayscale_image_combined_enhancement(
    colour_photo,
):
    image = prepare_grayscale_image(
        colour_photo,
        brightness=1.2,
        contrast=0.5,
    )

    assert image.getpixel((0, 0)) == 84
    assert image.getpixel((1, 0)) == 120
    assert image.getpixel((2, 0)) == 156


def test_prepare_grayscale_image_preserves_source(
    colour_photo,
):
    original_bytes = colour_photo.read_bytes()

    result = prepare_grayscale_image(
        colour_photo,
        brightness=1.2,
        contrast=0.95,
    )

    assert result.mode == "L"

    assert colour_photo.read_bytes() == original_bytes

    with Image.open(colour_photo) as original:
        assert original.mode == "RGB"
        assert original.size == (3, 1)


@pytest.mark.parametrize(
    ("brightness", "contrast", "message"),
    [
        (0, 1.0, "Brightness must be positive"),
        (-0.5, 1.0, "Brightness must be positive"),
        (1.0, 0, "Contrast must be positive"),
        (1.0, -0.5, "Contrast must be positive"),
    ],
)
def test_prepare_grayscale_image_invalid_enhancement(
    colour_photo,
    brightness,
    contrast,
    message,
):
    with pytest.raises(ValueError, match=message):
        prepare_grayscale_image(
            colour_photo,
            brightness=brightness,
            contrast=contrast,
        )


def test_prepare_grayscale_image_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        prepare_grayscale_image(tmp_path / "missing.png")
