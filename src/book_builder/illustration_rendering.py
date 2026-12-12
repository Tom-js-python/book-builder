from pathlib import Path

from reportlab.graphics import renderPDF
from reportlab.pdfgen.canvas import Canvas
from svglib.svglib import svg2rlg

from book_builder.image_processing import (
    ImagePlacement,
    calculate_image_placement,
    fit_image,
)


def draw_raster_illustration(
    canvas: Canvas,
    path: Path,
    box_x: float,
    box_y: float,
    box_width: float,
    box_height: float,
) -> ImagePlacement:
    """Fit and draw a raster illustration within a rectangular area."""
    placement = calculate_image_placement(
        path=path,
        box_x=box_x,
        box_y=box_y,
        box_width=box_width,
        box_height=box_height,
    )

    canvas.drawImage(
        str(path),
        placement.x,
        placement.y,
        width=placement.width,
        height=placement.height,
        mask="auto",
    )

    return placement


def draw_svg_illustration(
    canvas: Canvas,
    path: Path,
    box_x: float,
    box_y: float,
    box_width: float,
    box_height: float,
) -> ImagePlacement:
    """Fit and draw an SVG illustration as native vector artwork."""
    if not path.is_file():
        raise FileNotFoundError(f"SVG illustration not found: {path}")

    drawing = svg2rlg(str(path))

    if drawing is None:
        raise ValueError(f"Unable to load SVG illustration: {path}")

    placement = fit_image(
        image_width=drawing.width,
        image_height=drawing.height,
        box_x=box_x,
        box_y=box_y,
        box_width=box_width,
        box_height=box_height,
    )

    scale = placement.width / drawing.width

    drawing.scale(scale, scale)

    renderPDF.draw(
        drawing,
        canvas,
        x=placement.x,
        y=placement.y,
    )

    return placement


def draw_illustration(
    canvas: Canvas,
    path: Path,
    box_x: float,
    box_y: float,
    box_width: float,
    box_height: float,
) -> ImagePlacement:
    """Draw an illustration using the appropriate rendering method."""
    if path.suffix.lower() == ".svg":
        return draw_svg_illustration(
            canvas=canvas,
            path=path,
            box_x=box_x,
            box_y=box_y,
            box_width=box_width,
            box_height=box_height,
        )

    return draw_raster_illustration(
        canvas=canvas,
        path=path,
        box_x=box_x,
        box_y=box_y,
        box_width=box_width,
        box_height=box_height,
    )
