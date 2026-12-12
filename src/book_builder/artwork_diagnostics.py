from pathlib import Path
from xml.etree import ElementTree

from book_builder.image_processing import (
    ArtworkDiagnostic,
    ImagePlacement,
    SvgDiagnostic,
    create_image_diagnostic,
)

SVG_NAMESPACE = "http://www.w3.org/2000/svg"


def svg_contains_image_elements(path: Path) -> bool:
    """Check whether an SVG declares image elements."""
    root = ElementTree.parse(path).getroot()

    if root.tag not in (
        f"{{{SVG_NAMESPACE}}}svg",
        "svg",
    ):
        raise ValueError(f"File does not contain an SVG root element: {path}")

    return any(
        element.tag
        in (
            f"{{{SVG_NAMESPACE}}}image",
            "image",
        )
        for element in root.iter()
    )


def create_svg_diagnostic(
    path: Path,
    page_number: int,
    placement: ImagePlacement,
) -> SvgDiagnostic:
    """Create diagnostics for an SVG at its printed placement."""
    if page_number <= 0:
        raise ValueError("Page number must be positive.")

    if placement.width <= 0 or placement.height <= 0:
        raise ValueError("Placement dimensions must be positive.")

    return SvgDiagnostic(
        path=path,
        page_number=page_number,
        placement=placement,
        contains_image_elements=svg_contains_image_elements(path),
    )


def create_artwork_diagnostic(
    path: Path,
    page_number: int,
    placement: ImagePlacement,
) -> ArtworkDiagnostic:
    """Create format-specific diagnostics for placed artwork."""
    if path.suffix.lower() == ".svg":
        return create_svg_diagnostic(
            path=path,
            page_number=page_number,
            placement=placement,
        )

    return create_image_diagnostic(
        path=path,
        page_number=page_number,
        placement=placement,
    )
