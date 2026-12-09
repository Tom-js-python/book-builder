from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps


@dataclass(frozen=True)
class ImagePlacement:
    """Image dimensions and position in PDF points."""

    x: float
    y: float
    width: float
    height: float


def fit_image(
    image_width: int,
    image_height: int,
    box_x: float,
    box_y: float,
    box_width: float,
    box_height: float,
) -> ImagePlacement:
    """Fit and centre an image within a rectangular area."""
    if image_width <= 0 or image_height <= 0:
        raise ValueError("Image dimensions must be positive.")

    if box_width <= 0 or box_height <= 0:
        raise ValueError("Box dimensions must be positive.")

    scale = min(
        box_width / image_width,
        box_height / image_height,
    )

    width = image_width * scale
    height = image_height * scale

    x = box_x + (box_width - width) / 2
    y = box_y + (box_height - height) / 2

    return ImagePlacement(
        x=x,
        y=y,
        width=width,
        height=height,
    )


def get_image_dimensions(path: Path) -> tuple[int, int]:
    """Read the pixel dimensions of an image file."""
    with Image.open(path) as image:
        return image.size


def calculate_image_placement(
    path: Path,
    box_x: float,
    box_y: float,
    box_width: float,
    box_height: float,
) -> ImagePlacement:
    """Calculate the placement of an image within a box."""
    image_width, image_height = get_image_dimensions(path)

    return fit_image(
        image_width=image_width,
        image_height=image_height,
        box_x=box_x,
        box_y=box_y,
        box_width=box_width,
        box_height=box_height,
    )


def prepare_grayscale_image(
    path: Path,
    *,
    brightness: float = 1.0,
    contrast: float = 1.0,
) -> Image.Image:
    """Prepare a grayscale image for black-and-white printing."""
    if brightness <= 0:
        raise ValueError("Brightness must be positive.")

    if contrast <= 0:
        raise ValueError("Contrast must be positive.")

    with Image.open(path) as source:
        image = ImageOps.grayscale(source)

    if brightness != 1.0:
        image = ImageEnhance.Brightness(image).enhance(brightness)

    if contrast != 1.0:
        image = ImageEnhance.Contrast(image).enhance(contrast)

    return image
