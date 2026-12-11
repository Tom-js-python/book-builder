from math import cos, pi, sin
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

from book_builder.geometry import PageGeometry
from book_builder.image_processing import (
    ImagePlacement,
    calculate_image_placement,
    fit_image,
    prepare_grayscale_image,
)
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


def draw_star(
    canvas: Canvas,
    center_x: float,
    center_y: float,
    outer_radius: float,
    *,
    inner_radius_ratio: float = 0.45,
    line_width: float = 1.5,
) -> None:
    """Draw a five-pointed outlined star."""
    if outer_radius <= 0:
        raise ValueError("Outer radius must be positive.")

    if not 0 < inner_radius_ratio < 1:
        raise ValueError("Inner radius ratio must be between 0 and 1.")

    if line_width <= 0:
        raise ValueError("Line width must be positive.")

    inner_radius = outer_radius * inner_radius_ratio

    path = canvas.beginPath()

    for index in range(10):
        angle = pi / 2 + index * pi / 5

        radius = outer_radius if index % 2 == 0 else inner_radius

        x = center_x + radius * cos(angle)
        y = center_y + radius * sin(angle)

        if index == 0:
            path.moveTo(x, y)
        else:
            path.lineTo(x, y)

    path.close()

    canvas.saveState()

    try:
        canvas.setStrokeColorRGB(0, 0, 0)
        canvas.setFillColorRGB(1, 1, 1)
        canvas.setLineWidth(line_width)
        canvas.setLineJoin(1)

        canvas.drawPath(path, stroke=1, fill=1)
    finally:
        canvas.restoreState()


def draw_title_page(
    canvas: Canvas,
    metadata: BookMetadata,
    geometry: PageGeometry,
    illustration_path: Path | None = None,
) -> ImagePlacement | None:
    """Draw a book's title page."""
    font_family = metadata.interior_font

    top = geometry.top - 12

    placement: ImagePlacement | None = None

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

    return placement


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
) -> ImagePlacement:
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

    return placement


def draw_meet_the_cats_page(
    canvas: Canvas,
    metadata: BookMetadata,
    geometry: PageGeometry,
    content: SupportingContent,
    photo_path: Path | None = None,
) -> ImagePlacement | None:
    """Draw the introductory page about the real cats."""
    font_family = metadata.interior_font

    heading_font_size = 30
    body_font_size = 18
    caption_font_size = 12

    heading_gap = 48
    caption_gap = 8
    body_gap = 36
    paragraph_spacing = 14

    placement: ImagePlacement | None = None

    heading = create_centered_paragraph(
        content.heading,
        f"{font_family}-ExtraBold",
        heading_font_size,
    )

    _, heading_height = heading.wrap(
        geometry.content_width,
        geometry.content_height,
    )

    body_paragraphs = [
        create_centered_paragraph(
            text,
            f"{font_family}-Regular",
            body_font_size,
        )
        for text in content.paragraphs
    ]

    body_heights = [
        paragraph.wrap(
            geometry.content_width,
            geometry.content_height,
        )[1]
        for paragraph in body_paragraphs
    ]

    body_height = sum(body_heights) + paragraph_spacing * (len(body_paragraphs) - 1)

    caption = None
    caption_height = 0

    if photo_path is not None and metadata.photo_caption:
        caption = create_centered_paragraph(
            metadata.photo_caption,
            f"{font_family}-Italic",
            caption_font_size,
        )

        _, caption_height = caption.wrap(
            geometry.content_width,
            geometry.content_height,
        )

    fixed_height = heading_height + heading_gap + body_height

    if photo_path is not None:
        fixed_height += body_gap

        if caption is not None:
            fixed_height += caption_gap + caption_height

    if fixed_height > geometry.content_height:
        raise ValueError("Meet the Cats content exceeds the available page height.")

    photo = None
    photo_width = 0
    photo_height = 0

    if photo_path is not None:
        available_photo_height = geometry.content_height - fixed_height

        if available_photo_height <= 0:
            raise ValueError("Insufficient space for the Meet the Cats photo.")

        photo = prepare_grayscale_image(
            photo_path,
            brightness=metadata.photo_brightness,
            contrast=metadata.photo_contrast,
        )

        placement = fit_image(
            image_width=photo.width,
            image_height=photo.height,
            box_x=0,
            box_y=0,
            box_width=geometry.content_width,
            box_height=available_photo_height,
        )

        photo_width = placement.width
        photo_height = placement.height

    total_height = fixed_height + photo_height

    top = geometry.center_y + total_height / 2

    # Draw the heading.
    top -= heading_height
    heading.drawOn(canvas, geometry.left, top)
    top -= heading_gap

    # Draw the photograph and optional caption.
    if photo is not None:
        top -= photo_height

        placement = ImagePlacement(
            x=geometry.center_x - photo_width / 2,
            y=top,
            width=photo_width,
            height=photo_height,
        )

        canvas.drawImage(
            ImageReader(photo),
            placement.x,
            placement.y,
            width=placement.width,
            height=placement.height,
        )

        if caption is not None:
            top -= caption_gap + caption_height
            caption.drawOn(canvas, geometry.left, top)

        top -= body_gap

    # Draw the introductory paragraphs.
    for paragraph, height in zip(
        body_paragraphs,
        body_heights,
        strict=True,
    ):
        top -= height
        paragraph.drawOn(canvas, geometry.left, top)
        top -= paragraph_spacing

    return placement


def draw_activity_page(
    canvas: Canvas,
    metadata: BookMetadata,
    geometry: PageGeometry,
    content: SupportingContent,
) -> None:
    """Draw an activity page with space for drawing and writing."""
    font_family = metadata.interior_font

    heading_font_size = 30
    body_font_size = 18
    prompt_font_size = 18

    heading_gap = 24
    paragraph_spacing = 12
    drawing_gap = 30
    writing_gap = 30
    writing_space = 36

    star_radius = 14
    star_line_width = 1.5
    border_line_width = 2
    corner_radius = 12

    minimum_drawing_height = 144

    # Separate the instructions from the final writing prompt.
    if len(content.paragraphs) < 2:
        raise ValueError("Activity page requires instructions and a writing prompt.")

    instructions = content.paragraphs[:-1]
    writing_prompt = content.paragraphs[-1]

    # Create and measure the heading.
    heading = create_centered_paragraph(
        content.heading,
        f"{font_family}-ExtraBold",
        heading_font_size,
    )

    _, heading_height = heading.wrap(
        geometry.content_width,
        geometry.content_height,
    )

    # Create and measure the instructions.
    instruction_paragraphs = [
        create_centered_paragraph(
            text,
            f"{font_family}-Regular",
            body_font_size,
        )
        for text in instructions
    ]

    instruction_heights = [
        paragraph.wrap(
            geometry.content_width,
            geometry.content_height,
        )[1]
        for paragraph in instruction_paragraphs
    ]

    instructions_height = sum(instruction_heights) + paragraph_spacing * (
        len(instruction_paragraphs) - 1
    )

    # Create and measure the left-aligned writing prompt.
    prompt_style = ParagraphStyle(
        name="ActivityWritingPrompt",
        fontName=f"{font_family}-SemiBold",
        fontSize=prompt_font_size,
        leading=prompt_font_size * 1.2,
        alignment=TA_LEFT,
    )

    prompt = Paragraph(
        escape(writing_prompt),
        prompt_style,
    )

    _, prompt_height = prompt.wrap(
        geometry.content_width,
        geometry.content_height,
    )

    # Calculate the drawing area's vertical boundaries.
    heading_top = geometry.top - 12

    instructions_bottom = (
        heading_top - heading_height - heading_gap - instructions_height
    )

    drawing_top = instructions_bottom - drawing_gap

    prompt_bottom = geometry.bottom + writing_space
    prompt_top = prompt_bottom + prompt_height

    drawing_bottom = prompt_top + writing_gap

    drawing_height = drawing_top - drawing_bottom

    # Inset the border so the stars remain inside the margins.
    drawing_inset = star_radius + star_line_width / 2

    drawing_left = geometry.left + drawing_inset
    drawing_right = geometry.right - drawing_inset

    drawing_width = drawing_right - drawing_left

    if drawing_height < minimum_drawing_height:
        raise ValueError(
            "Insufficient vertical space for the activity page drawing area."
        )

    if drawing_width <= 0:
        raise ValueError(
            "Insufficient horizontal space for the activity page drawing area."
        )

    # Draw the heading.
    top = heading_top - heading_height

    heading.drawOn(canvas, geometry.left, top)

    top -= heading_gap

    # Draw the instructions.
    for paragraph, height in zip(
        instruction_paragraphs,
        instruction_heights,
        strict=True,
    ):
        top -= height
        paragraph.drawOn(canvas, geometry.left, top)
        top -= paragraph_spacing

    # Draw the rounded border.
    canvas.saveState()

    try:
        canvas.setStrokeColorRGB(0, 0, 0)
        canvas.setLineWidth(border_line_width)

        canvas.roundRect(
            drawing_left,
            drawing_bottom,
            drawing_width,
            drawing_height,
            corner_radius,
            stroke=1,
            fill=0,
        )
    finally:
        canvas.restoreState()

    # Draw the four decorative corner stars.
    for x in (drawing_left, drawing_right):
        for y in (drawing_bottom, drawing_top):
            draw_star(
                canvas,
                x,
                y,
                star_radius,
                line_width=star_line_width,
            )

    # Draw the writing prompt.
    prompt.drawOn(
        canvas,
        geometry.left,
        prompt_bottom,
    )

    # Draw the handwriting line.
    canvas.saveState()

    try:
        canvas.setStrokeColorRGB(0, 0, 0)
        canvas.setLineWidth(1)

        canvas.line(
            geometry.left,
            geometry.bottom + 0.5,
            geometry.right,
            geometry.bottom + 0.5,
        )
    finally:
        canvas.restoreState()
