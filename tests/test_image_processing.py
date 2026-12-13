import pytest
from PIL import Image, UnidentifiedImageError

from book_builder.image_processing import (
    ArtworkDiagnostic,
    ImageDiagnostic,
    ImagePlacement,
    ImageResolution,
    SvgDiagnostic,
    calculate_effective_resolution,
    calculate_image_placement,
    create_image_diagnostic,
    fit_image,
    get_effective_resolution,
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


def test_fit_image_with_fractional_dimensions():
    placement = fit_image(
        image_width=150.5,
        image_height=200.5,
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


@pytest.mark.parametrize(
    ("horizontal_ppi", "vertical_ppi", "expected"),
    [
        (300.0, 300.0, 300.0),
        (250.0, 300.0, 250.0),
        (300.0, 250.0, 250.0),
    ],
)
def test_image_resolution_minimum_ppi(
    horizontal_ppi,
    vertical_ppi,
    expected,
):
    resolution = ImageResolution(
        horizontal_ppi=horizontal_ppi,
        vertical_ppi=vertical_ppi,
    )

    assert resolution.horizontal_ppi == horizontal_ppi
    assert resolution.vertical_ppi == vertical_ppi
    assert resolution.minimum_ppi == expected


def test_calculate_effective_resolution():
    placement = ImagePlacement(
        x=36,
        y=36,
        width=360,
        height=432,
    )

    resolution = calculate_effective_resolution(
        image_width=1500,
        image_height=1800,
        placement=placement,
    )

    assert resolution.horizontal_ppi == pytest.approx(300)
    assert resolution.vertical_ppi == pytest.approx(300)
    assert resolution.minimum_ppi == pytest.approx(300)


def test_calculate_effective_resolution_different_axes():
    placement = ImagePlacement(
        x=0,
        y=0,
        width=360,
        height=432,
    )

    resolution = calculate_effective_resolution(
        image_width=1500,
        image_height=1200,
        placement=placement,
    )

    assert resolution.horizontal_ppi == pytest.approx(300)
    assert resolution.vertical_ppi == pytest.approx(200)
    assert resolution.minimum_ppi == pytest.approx(200)


@pytest.mark.parametrize(
    ("printed_size", "expected_ppi"),
    [
        (144, 600),
        (288, 300),
        (432, 200),
    ],
)
def test_calculate_effective_resolution_at_different_sizes(
    printed_size,
    expected_ppi,
):
    placement = ImagePlacement(
        x=0,
        y=0,
        width=printed_size,
        height=printed_size,
    )

    resolution = calculate_effective_resolution(
        image_width=1200,
        image_height=1200,
        placement=placement,
    )

    assert resolution.horizontal_ppi == pytest.approx(expected_ppi)
    assert resolution.vertical_ppi == pytest.approx(expected_ppi)
    assert resolution.minimum_ppi == pytest.approx(expected_ppi)


def test_calculate_effective_resolution_after_fitting():
    placement = fit_image(
        image_width=1200,
        image_height=1800,
        box_x=36,
        box_y=36,
        box_width=540,
        box_height=432,
    )

    resolution = calculate_effective_resolution(
        image_width=1200,
        image_height=1800,
        placement=placement,
    )

    assert placement.width == pytest.approx(288)
    assert placement.height == pytest.approx(432)

    assert resolution.horizontal_ppi == pytest.approx(300)
    assert resolution.vertical_ppi == pytest.approx(300)


@pytest.mark.parametrize(
    ("image_width", "image_height"),
    [
        (0, 1200),
        (-100, 1200),
        (1200, 0),
        (1200, -100),
    ],
)
def test_calculate_effective_resolution_invalid_image_dimensions(
    image_width,
    image_height,
):
    placement = ImagePlacement(
        x=0,
        y=0,
        width=360,
        height=360,
    )

    with pytest.raises(
        ValueError,
        match="Image dimensions must be positive",
    ):
        calculate_effective_resolution(
            image_width=image_width,
            image_height=image_height,
            placement=placement,
        )


@pytest.mark.parametrize(
    ("width", "height"),
    [
        (0, 360),
        (-100, 360),
        (360, 0),
        (360, -100),
    ],
)
def test_calculate_effective_resolution_invalid_placement_dimensions(
    width,
    height,
):
    placement = ImagePlacement(
        x=0,
        y=0,
        width=width,
        height=height,
    )

    with pytest.raises(
        ValueError,
        match="Placement dimensions must be positive",
    ):
        calculate_effective_resolution(
            image_width=1200,
            image_height=1200,
            placement=placement,
        )


def test_get_effective_resolution(tmp_path):
    image_path = tmp_path / "illustration.png"

    Image.new(
        "RGB",
        (1200, 1800),
        "white",
    ).save(image_path)

    placement = ImagePlacement(
        x=36,
        y=36,
        width=288,
        height=432,
    )

    resolution = get_effective_resolution(
        path=image_path,
        placement=placement,
    )

    assert resolution.horizontal_ppi == pytest.approx(300)
    assert resolution.vertical_ppi == pytest.approx(300)
    assert resolution.minimum_ppi == pytest.approx(300)


def test_get_effective_resolution_missing_file(tmp_path):
    image_path = tmp_path / "missing.png"

    placement = ImagePlacement(
        x=0,
        y=0,
        width=360,
        height=360,
    )

    with pytest.raises(FileNotFoundError):
        get_effective_resolution(
            path=image_path,
            placement=placement,
        )


def test_image_diagnostic(tmp_path):
    image_path = tmp_path / "illustration.png"

    placement = ImagePlacement(
        x=36,
        y=72,
        width=360,
        height=432,
    )

    resolution = ImageResolution(
        horizontal_ppi=300,
        vertical_ppi=300,
    )

    diagnostic = ImageDiagnostic(
        path=image_path,
        page_number=3,
        pixel_width=1500,
        pixel_height=1800,
        placement=placement,
        resolution=resolution,
    )

    assert diagnostic.path == image_path
    assert diagnostic.page_number == 3
    assert diagnostic.pixel_width == 1500
    assert diagnostic.pixel_height == 1800
    assert diagnostic.placement == placement
    assert diagnostic.resolution == resolution

    assert diagnostic.printed_width == pytest.approx(5)
    assert diagnostic.printed_height == pytest.approx(6)

    assert isinstance(diagnostic, ArtworkDiagnostic)


def test_image_diagnostic_fractional_printed_dimensions(tmp_path):
    diagnostic = ImageDiagnostic(
        path=tmp_path / "illustration.png",
        page_number=1,
        pixel_width=1575,
        pixel_height=1725,
        placement=ImagePlacement(
            x=36,
            y=36,
            width=378,
            height=414,
        ),
        resolution=ImageResolution(
            horizontal_ppi=300,
            vertical_ppi=300,
        ),
    )

    assert diagnostic.printed_width == pytest.approx(5.25)
    assert diagnostic.printed_height == pytest.approx(5.75)


def test_create_image_diagnostic(tmp_path):
    image_path = tmp_path / "illustration.png"

    Image.new(
        "RGB",
        (1200, 1800),
        "white",
    ).save(image_path)

    placement = ImagePlacement(
        x=36,
        y=72,
        width=288,
        height=432,
    )

    diagnostic = create_image_diagnostic(
        path=image_path,
        page_number=5,
        placement=placement,
    )

    assert isinstance(diagnostic, ImageDiagnostic)

    assert diagnostic.path == image_path
    assert diagnostic.page_number == 5
    assert diagnostic.pixel_width == 1200
    assert diagnostic.pixel_height == 1800
    assert diagnostic.placement == placement

    assert diagnostic.printed_width == pytest.approx(4)
    assert diagnostic.printed_height == pytest.approx(6)

    assert diagnostic.resolution.horizontal_ppi == pytest.approx(300)
    assert diagnostic.resolution.vertical_ppi == pytest.approx(300)
    assert diagnostic.resolution.minimum_ppi == pytest.approx(300)


def test_create_image_diagnostic_low_resolution(tmp_path):
    image_path = tmp_path / "illustration.png"

    Image.new(
        "RGB",
        (600, 900),
        "white",
    ).save(image_path)

    placement = ImagePlacement(
        x=36,
        y=36,
        width=288,
        height=432,
    )

    diagnostic = create_image_diagnostic(
        path=image_path,
        page_number=3,
        placement=placement,
    )

    assert diagnostic.pixel_width == 600
    assert diagnostic.pixel_height == 900

    assert diagnostic.resolution.horizontal_ppi == pytest.approx(150)
    assert diagnostic.resolution.vertical_ppi == pytest.approx(150)
    assert diagnostic.resolution.minimum_ppi == pytest.approx(150)


@pytest.mark.parametrize("page_number", [0, -1])
def test_create_image_diagnostic_invalid_page_number(
    tmp_path,
    page_number,
):
    image_path = tmp_path / "illustration.png"

    placement = ImagePlacement(
        x=36,
        y=36,
        width=360,
        height=432,
    )

    with pytest.raises(
        ValueError,
        match="Page number must be positive",
    ):
        create_image_diagnostic(
            path=image_path,
            page_number=page_number,
            placement=placement,
        )


def test_create_image_diagnostic_missing_file(tmp_path):
    image_path = tmp_path / "missing.png"

    placement = ImagePlacement(
        x=36,
        y=36,
        width=360,
        height=432,
    )

    with pytest.raises(FileNotFoundError):
        create_image_diagnostic(
            path=image_path,
            page_number=1,
            placement=placement,
        )


def test_create_image_diagnostic_invalid_placement(tmp_path):
    image_path = tmp_path / "illustration.png"

    Image.new(
        "RGB",
        (600, 900),
        "white",
    ).save(image_path)

    placement = ImagePlacement(
        x=36,
        y=36,
        width=0,
        height=432,
    )

    with pytest.raises(
        ValueError,
        match="Placement dimensions must be positive",
    ):
        create_image_diagnostic(
            path=image_path,
            page_number=1,
            placement=placement,
        )


def test_artwork_diagnostic(tmp_path):
    path = tmp_path / "artwork.svg"

    placement = ImagePlacement(
        x=36,
        y=72,
        width=360,
        height=432,
    )

    diagnostic = ArtworkDiagnostic(
        path=path,
        page_number=3,
        placement=placement,
    )

    assert diagnostic.path == path
    assert diagnostic.page_number == 3
    assert diagnostic.placement == placement

    assert diagnostic.printed_width == pytest.approx(5)
    assert diagnostic.printed_height == pytest.approx(6)


def test_svg_diagnostic(tmp_path):
    path = tmp_path / "illustration.svg"

    placement = ImagePlacement(
        x=36,
        y=72,
        width=378,
        height=414,
    )

    diagnostic = SvgDiagnostic(
        path=path,
        page_number=5,
        placement=placement,
        contains_image_elements=False,
    )

    assert isinstance(diagnostic, ArtworkDiagnostic)

    assert diagnostic.path == path
    assert diagnostic.page_number == 5
    assert diagnostic.placement == placement

    assert diagnostic.contains_image_elements is False

    assert diagnostic.printed_width == pytest.approx(5.25)
    assert diagnostic.printed_height == pytest.approx(5.75)
