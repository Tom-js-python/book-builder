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
    image_width: float,
    image_height: float,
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


@dataclass(frozen=True)
class ImageResolution:
    """Effective image resolution at its printed dimensions."""

    horizontal_ppi: float
    vertical_ppi: float

    @property
    def minimum_ppi(self) -> float:
        """Return the lower of the two effective resolutions."""
        return min(
            self.horizontal_ppi,
            self.vertical_ppi,
        )


@dataclass(frozen=True)
class ArtworkDiagnostic:
    """Common diagnostic information about artwork placed in a book."""

    path: Path
    page_number: int
    placement: ImagePlacement

    @property
    def printed_width(self) -> float:
        """Return the printed width in inches."""
        return self.placement.width / 72

    @property
    def printed_height(self) -> float:
        """Return the printed height in inches."""
        return self.placement.height / 72


@dataclass(frozen=True)
class ImageDiagnostic(ArtworkDiagnostic):
    """Diagnostic information about a raster image."""

    pixel_width: int
    pixel_height: int
    resolution: ImageResolution


@dataclass(frozen=True)
class SvgDiagnostic(ArtworkDiagnostic):
    """Diagnostic information about an SVG illustration."""

    contains_image_elements: bool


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


def calculate_effective_resolution(
    image_width: int,
    image_height: int,
    placement: ImagePlacement,
) -> ImageResolution:
    """Calculate effective PPI from pixels and printed dimensions."""
    if image_width <= 0 or image_height <= 0:
        raise ValueError("Image dimensions must be positive.")

    if placement.width <= 0 or placement.height <= 0:
        raise ValueError("Placement dimensions must be positive.")

    points_per_inch = 72

    printed_width = placement.width / points_per_inch
    printed_height = placement.height / points_per_inch

    return ImageResolution(
        horizontal_ppi=image_width / printed_width,
        vertical_ppi=image_height / printed_height,
    )


def get_effective_resolution(
    path: Path,
    placement: ImagePlacement,
) -> ImageResolution:
    """Calculate the effective print resolution of an image file."""
    image_width, image_height = get_image_dimensions(path)

    return calculate_effective_resolution(
        image_width=image_width,
        image_height=image_height,
        placement=placement,
    )


def create_image_diagnostic(
    path: Path,
    page_number: int,
    placement: ImagePlacement,
) -> ImageDiagnostic:
    """Create diagnostics for an image at its printed placement."""
    if page_number <= 0:
        raise ValueError("Page number must be positive.")

    pixel_width, pixel_height = get_image_dimensions(path)

    resolution = calculate_effective_resolution(
        image_width=pixel_width,
        image_height=pixel_height,
        placement=placement,
    )

    return ImageDiagnostic(
        path=path,
        page_number=page_number,
        pixel_width=pixel_width,
        pixel_height=pixel_height,
        placement=placement,
        resolution=resolution,
    )
