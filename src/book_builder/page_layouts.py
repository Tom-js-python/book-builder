from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

from book_builder.geometry import PageGeometry
from book_builder.image_processing import calculate_image_placement
from book_builder.models import (
    BookMetadata,
    StoryPage,
    SupportingContent,
)


def create_centered_paragraph(
    text: str,
    font_name: str,
    font_size: float,
) -> Paragraph:
    """Create a centred paragraph with plain-text content."""
    style = ParagraphStyle(
        name="CenteredText",
        fontName=font_name,
        fontSize=font_size,
        leading=font_size * 1.2,
        alignment=TA_CENTER,
    )

    formatted_text = escape(text).replace("\n", "<br/>")

    return Paragraph(formatted_text, style)


def draw_centered_paragraph(
    canvas: Canvas,
    text: str,
    font_name: str,
    font_size: float,
    geometry: PageGeometry,
    top: float,
) -> float:
    """Draw centred text and return its bottom coordinate."""
    paragraph = create_centered_paragraph(
        text,
        font_name,
        font_size,
    )

    _, height = paragraph.wrap(
        geometry.content_width,
        geometry.content_height,
    )

    bottom = top - height

    paragraph.drawOn(
        canvas,
        geometry.left,
        bottom,
    )

    return bottom


def draw_title_page(
    canvas: Canvas,
    metadata: BookMetadata,
    geometry: PageGeometry,
    illustration_path: Path | None = None,
) -> None:
    """Draw a book's title page."""
    font_family = metadata.interior_font

    top = geometry.top - 12

    if metadata.series_title:
        top = draw_centered_paragraph(
            canvas,
            metadata.series_title,
            f"{font_family}-SemiBold",
            18,
            geometry,
            top,
        )

        top -= 30

    top = draw_centered_paragraph(
        canvas,
        metadata.display_title,
        f"{font_family}-ExtraBold",
        36,
        geometry,
        top,
    )

    if metadata.subtitle:
        top -= 12

        top = draw_centered_paragraph(
            canvas,
            metadata.subtitle,
            f"{font_family}-Regular",
            20,
            geometry,
            top,
        )

    credit_top = geometry.bottom + 36

    image_bottom = credit_top + 24
    image_top = top - 24

    if illustration_path is not None:
        placement = calculate_image_placement(
            path=illustration_path,
            box_x=geometry.left,
            box_y=image_bottom,
            box_width=geometry.content_width,
            box_height=image_top - image_bottom,
        )

        canvas.drawImage(
            str(illustration_path),
            placement.x,
            placement.y,
            width=placement.width,
            height=placement.height,
            mask="auto",
        )

    draw_centered_paragraph(
        canvas,
        f"Created by {metadata.author}",
        f"{font_family}-SemiBold",
        20,
        geometry,
        credit_top,
    )


def draw_copyright_page(
    canvas: Canvas,
    metadata: BookMetadata,
    geometry: PageGeometry,
    content: SupportingContent,
) -> None:
    """Draw a bottom-aligned copyright page."""
    font_family = metadata.interior_font
    paragraph_spacing = 10

    paragraphs = [
        create_centered_paragraph(
            content.heading,
            f"{font_family}-Bold",
            16,
        )
    ]

    paragraphs.extend(
        create_centered_paragraph(
            text,
            f"{font_family}-Regular",
            12,
        )
        for text in content.paragraphs
    )

    heights = [
        paragraph.wrap(
            geometry.content_width,
            geometry.content_height,
        )[1]
        for paragraph in paragraphs
    ]

    total_height = sum(heights) + paragraph_spacing * (len(paragraphs) - 1)

    if total_height > geometry.content_height:
        raise ValueError("Copyright content exceeds the available page height.")

    top = geometry.center_y + total_height / 2

    for paragraph, height in zip(
        paragraphs,
        heights,
        strict=True,
    ):
        top -= height

        paragraph.drawOn(
            canvas,
            geometry.left,
            top,
        )

        top -= paragraph_spacing


def draw_story_page(
    canvas: Canvas,
    metadata: BookMetadata,
    geometry: PageGeometry,
    story_page: StoryPage,
    illustration_path: Path,
) -> None:
    """Draw an illustrated story page."""
    font_family = metadata.interior_font

    text_area_height = 108
    illustration_gap = 18

    paragraph = create_centered_paragraph(
        story_page.display_text,
        f"{font_family}-Regular",
        metadata.story_font_size,
    )

    _, text_height = paragraph.wrap(
        geometry.content_width,
        text_area_height,
    )

    if text_height > text_area_height:
        raise ValueError(
            f"Story text on page {story_page.page_number} "
            "exceeds the available text area."
        )

    text_bottom = geometry.top - text_area_height + (text_area_height - text_height) / 2

    illustration_height = geometry.content_height - text_area_height - illustration_gap

    placement = calculate_image_placement(
        path=illustration_path,
        box_x=geometry.left,
        box_y=geometry.bottom,
        box_width=geometry.content_width,
        box_height=illustration_height,
    )

    paragraph.drawOn(
        canvas,
        geometry.left,
        text_bottom,
    )

    canvas.drawImage(
        str(illustration_path),
        placement.x,
        placement.y,
        width=placement.width,
        height=placement.height,
        mask="auto",
    )
