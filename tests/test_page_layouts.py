from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from PIL import Image
from reportlab.lib.enums import TA_CENTER

from book_builder.geometry import PageGeometry
from book_builder.image_processing import ImagePlacement
from book_builder.metadata import load_metadata
from book_builder.models import StoryPage, SupportingContent
from book_builder.page_layouts import (
    draw_centered_paragraph,
    draw_copyright_page,
    draw_meet_the_cats_page,
    draw_story_page,
    draw_title_page,
)


@pytest.fixture
def metadata():
    path = Path(__file__).parent / "fixtures" / "metadata.txt"
    return load_metadata(path)


@pytest.fixture
def geometry(metadata):
    return PageGeometry.from_metadata(metadata)


@pytest.fixture
def canvas():
    return Mock()


@pytest.fixture
def copyright_content():
    return SupportingContent(
        heading="The Enchanted Forest",
        paragraphs=[
            "First edition, 2026",
            "Copyright © 2026 Example Author.",
            "Independently published.",
        ],
    )


@pytest.fixture
def story_page():
    return StoryPage(
        page_number=1,
        story_text="Two little cats\\nlived beside a forest.",
        illustration_description="Two cats beside a forest.",
    )


@pytest.fixture
def meet_the_cats_content():
    return SupportingContent(
        heading="Meet the Real Cats!",
        paragraphs=[
            "These are two real Siamese cats.",
            "They inspired this magical adventure.",
        ],
    )


@pytest.fixture
def meet_the_cats_photo(tmp_path):
    photo_path = tmp_path / "MeetTheCats.png"

    with Image.new(
        "RGB",
        (600, 300),
        "grey",
    ) as image:
        image.save(photo_path)

    return photo_path


def test_draw_centered_paragraph(canvas, geometry):
    with patch("book_builder.page_layouts.Paragraph") as mock_paragraph:
        paragraph = mock_paragraph.return_value
        paragraph.wrap.return_value = (540, 48)

        bottom = draw_centered_paragraph(
            canvas=canvas,
            text="Example text",
            font_name="Nunito-Regular",
            font_size=20,
            geometry=geometry,
            top=700,
        )

    assert bottom == 652

    paragraph.wrap.assert_called_once_with(
        geometry.content_width,
        geometry.content_height,
    )

    paragraph.drawOn.assert_called_once_with(
        canvas,
        geometry.left,
        652,
    )

    text, style = mock_paragraph.call_args.args

    assert text == "Example text"
    assert style.fontName == "Nunito-Regular"
    assert style.fontSize == 20
    assert style.leading == 24
    assert style.alignment == TA_CENTER


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Toby & Mr. T", "Toby &amp; Mr. T"),
        ("A < B", "A &lt; B"),
        ("A > B", "A &gt; B"),
        ("First\nSecond", "First<br/>Second"),
        ("A & B\nC < D", "A &amp; B<br/>C &lt; D"),
    ],
)
def test_paragraph_text_formatting(
    canvas,
    geometry,
    text,
    expected,
):
    with patch("book_builder.page_layouts.Paragraph") as mock_paragraph:
        mock_paragraph.return_value.wrap.return_value = (
            540,
            48,
        )

        draw_centered_paragraph(
            canvas=canvas,
            text=text,
            font_name="Nunito-Regular",
            font_size=20,
            geometry=geometry,
            top=700,
        )

    actual_text = mock_paragraph.call_args.args[0]

    assert actual_text == expected


def test_draw_complete_title_page(
    canvas,
    metadata,
    geometry,
):
    illustration_path = Path("TitleIllustration.png")

    metadata.title_page_title = "The Enchanted\nForest"

    placement = ImagePlacement(
        x=100,
        y=120,
        width=400,
        height=420,
    )

    with (
        patch("book_builder.page_layouts.draw_centered_paragraph") as mock_draw,
        patch("book_builder.page_layouts.calculate_image_placement") as mock_placement,
    ):
        mock_draw.side_effect = [
            722.4,
            606,
            570,
            48,
        ]

        mock_placement.return_value = placement

        draw_title_page(
            canvas,
            metadata,
            geometry,
            illustration_path,
        )

    assert mock_draw.call_count == 4

    calls = mock_draw.call_args_list

    assert calls[0].args == (
        canvas,
        metadata.series_title,
        "Nunito-SemiBold",
        18,
        geometry,
        744,
    )

    assert calls[1].args == (
        canvas,
        "The Enchanted\nForest",
        "Nunito-ExtraBold",
        36,
        geometry,
        692.4,
    )

    assert calls[2].args == (
        canvas,
        metadata.subtitle,
        "Nunito-Regular",
        20,
        geometry,
        594,
    )

    assert calls[3].args == (
        canvas,
        f"Created by {metadata.author}",
        "Nunito-SemiBold",
        20,
        geometry,
        72,
    )

    mock_placement.assert_called_once_with(
        path=illustration_path,
        box_x=36,
        box_y=96,
        box_width=540,
        box_height=450,
    )

    canvas.drawImage.assert_called_once_with(
        str(illustration_path),
        100,
        120,
        width=400,
        height=420,
        mask="auto",
    )


@pytest.mark.parametrize(
    ("has_series", "has_subtitle"),
    [
        (False, False),
        (True, False),
        (False, True),
        (True, True),
    ],
)
def test_title_page_optional_content(
    canvas,
    metadata,
    geometry,
    has_series,
    has_subtitle,
):
    if not has_series:
        metadata.series_title = None

    if not has_subtitle:
        metadata.subtitle = None

    with (
        patch("book_builder.page_layouts.draw_centered_paragraph") as mock_draw,
        patch("book_builder.page_layouts.calculate_image_placement") as mock_placement,
    ):
        mock_draw.return_value = 500

        draw_title_page(
            canvas,
            metadata,
            geometry,
        )

    expected_texts = []

    if has_series:
        expected_texts.append(metadata.series_title)

    expected_texts.append(metadata.main_title)

    if has_subtitle:
        expected_texts.append(metadata.subtitle)

    expected_texts.append(f"Created by {metadata.author}")

    actual_texts = [call.args[1] for call in mock_draw.call_args_list]

    assert actual_texts == expected_texts

    mock_placement.assert_not_called()
    canvas.drawImage.assert_not_called()


def test_draw_copyright_page(
    canvas,
    metadata,
    geometry,
    copyright_content,
):
    heading = Mock()
    paragraph_one = Mock()
    paragraph_two = Mock()
    paragraph_three = Mock()

    heading.wrap.return_value = (540, 20)
    paragraph_one.wrap.return_value = (540, 15)
    paragraph_two.wrap.return_value = (540, 30)
    paragraph_three.wrap.return_value = (540, 15)

    paragraphs = [
        heading,
        paragraph_one,
        paragraph_two,
        paragraph_three,
    ]

    with patch("book_builder.page_layouts.create_centered_paragraph") as mock_create:
        mock_create.side_effect = paragraphs

        draw_copyright_page(
            canvas,
            metadata,
            geometry,
            copyright_content,
        )

    assert mock_create.call_count == 4

    calls = mock_create.call_args_list

    assert calls[0].args == (
        copyright_content.heading,
        "Nunito-Bold",
        16,
    )

    for call, text in zip(
        calls[1:],
        copyright_content.paragraphs,
        strict=True,
    ):
        assert call.args == (
            text,
            "Nunito-Regular",
            12,
        )

    for paragraph in paragraphs:
        paragraph.wrap.assert_called_once_with(
            geometry.content_width,
            geometry.content_height,
        )

    heading.drawOn.assert_called_once_with(canvas, 36, 431)

    paragraph_one.drawOn.assert_called_once_with(canvas, 36, 406)

    paragraph_two.drawOn.assert_called_once_with(canvas, 36, 366)

    paragraph_three.drawOn.assert_called_once_with(canvas, 36, 341)


def test_copyright_page_content_overflow(
    canvas,
    metadata,
    geometry,
    copyright_content,
):
    paragraph = Mock()

    paragraph.wrap.return_value = (
        geometry.content_width,
        geometry.content_height,
    )

    with patch("book_builder.page_layouts.create_centered_paragraph") as mock_create:
        mock_create.return_value = paragraph

        with pytest.raises(
            ValueError,
            match="Copyright content exceeds the available page height",
        ):
            draw_copyright_page(
                canvas,
                metadata,
                geometry,
                copyright_content,
            )

    paragraph.drawOn.assert_not_called()


def test_draw_story_page(
    canvas,
    metadata,
    geometry,
    story_page,
):
    illustration_path = Path("Image01.png")

    paragraph = Mock()
    paragraph.wrap.return_value = (540, 52.8)

    placement = ImagePlacement(
        x=36,
        y=63,
        width=540,
        height=540,
    )

    with (
        patch("book_builder.page_layouts.create_centered_paragraph") as mock_create,
        patch("book_builder.page_layouts.calculate_image_placement") as mock_placement,
    ):
        mock_create.return_value = paragraph
        mock_placement.return_value = placement

        draw_story_page(
            canvas,
            metadata,
            geometry,
            story_page,
            illustration_path,
        )

    mock_create.assert_called_once_with(
        "Two little cats\nlived beside a forest.",
        "Nunito-Regular",
        22,
    )

    paragraph.wrap.assert_called_once_with(
        540,
        108,
    )

    paragraph.drawOn.assert_called_once()

    actual_canvas, x, y = paragraph.drawOn.call_args.args

    assert actual_canvas is canvas
    assert x == 36
    assert y == pytest.approx(675.6)

    mock_placement.assert_called_once_with(
        path=illustration_path,
        box_x=36,
        box_y=36,
        box_width=540,
        box_height=594,
    )

    canvas.drawImage.assert_called_once_with(
        str(illustration_path),
        36,
        63,
        width=540,
        height=540,
        mask="auto",
    )


def test_story_page_uses_metadata_font_size(
    canvas,
    metadata,
    geometry,
    story_page,
):
    metadata.story_font_size = 18

    paragraph = Mock()
    paragraph.wrap.return_value = (540, 43.2)

    with (
        patch("book_builder.page_layouts.create_centered_paragraph") as mock_create,
        patch("book_builder.page_layouts.calculate_image_placement") as mock_placement,
    ):
        mock_create.return_value = paragraph

        mock_placement.return_value = ImagePlacement(
            x=36,
            y=63,
            width=540,
            height=540,
        )

        draw_story_page(
            canvas,
            metadata,
            geometry,
            story_page,
            Path("Image01.png"),
        )

    mock_create.assert_called_once_with(
        story_page.display_text,
        "Nunito-Regular",
        18,
    )


def test_story_page_text_overflow(
    canvas,
    metadata,
    geometry,
    story_page,
):
    paragraph = Mock()
    paragraph.wrap.return_value = (540, 132)

    with (
        patch("book_builder.page_layouts.create_centered_paragraph") as mock_create,
        patch("book_builder.page_layouts.calculate_image_placement") as mock_placement,
    ):
        mock_create.return_value = paragraph

        with pytest.raises(
            ValueError,
            match=("Story text on page 1 exceeds the available text area"),
        ):
            draw_story_page(
                canvas,
                metadata,
                geometry,
                story_page,
                Path("Image01.png"),
            )

    paragraph.drawOn.assert_not_called()
    mock_placement.assert_not_called()
    canvas.drawImage.assert_not_called()


def test_story_page_text_fits_exactly(
    canvas,
    metadata,
    geometry,
    story_page,
):
    paragraph = Mock()
    paragraph.wrap.return_value = (540, 108)

    with (
        patch("book_builder.page_layouts.create_centered_paragraph") as mock_create,
        patch("book_builder.page_layouts.calculate_image_placement") as mock_placement,
    ):
        mock_create.return_value = paragraph

        mock_placement.return_value = ImagePlacement(
            x=36,
            y=63,
            width=540,
            height=540,
        )

        draw_story_page(
            canvas,
            metadata,
            geometry,
            story_page,
            Path("Image01.png"),
        )

    paragraph.drawOn.assert_called_once_with(
        canvas,
        36,
        648,
    )

    canvas.drawImage.assert_called_once()


def test_draw_meet_the_cats_page(
    canvas,
    metadata,
    geometry,
    meet_the_cats_content,
    meet_the_cats_photo,
):
    metadata.photo_brightness = 1.2
    metadata.photo_contrast = 0.95
    metadata.photo_caption = "Two cats snuggling together."

    heading = Mock()
    heading.wrap.return_value = (540, 36)

    paragraph_one = Mock()
    paragraph_one.wrap.return_value = (540, 43.2)

    paragraph_two = Mock()
    paragraph_two.wrap.return_value = (540, 21.6)

    caption = Mock()
    caption.wrap.return_value = (540, 14.4)

    with Image.new("L", (600, 300)) as photo:
        with (
            patch("book_builder.page_layouts.create_centered_paragraph") as mock_create,
            patch("book_builder.page_layouts.prepare_grayscale_image") as mock_prepare,
            patch("book_builder.page_layouts.ImageReader") as mock_reader,
        ):
            mock_create.side_effect = [
                heading,
                paragraph_one,
                paragraph_two,
                caption,
            ]

            mock_prepare.return_value = photo

            draw_meet_the_cats_page(
                canvas,
                metadata,
                geometry,
                meet_the_cats_content,
                meet_the_cats_photo,
            )

        mock_reader.assert_called_once_with(photo)

    mock_prepare.assert_called_once_with(
        meet_the_cats_photo,
        brightness=1.2,
        contrast=0.95,
    )

    assert mock_create.call_count == 4

    calls = mock_create.call_args_list

    assert calls[0].args == (
        meet_the_cats_content.heading,
        "Nunito-ExtraBold",
        30,
    )

    assert calls[1].args == (
        meet_the_cats_content.paragraphs[0],
        "Nunito-Regular",
        18,
    )

    assert calls[2].args == (
        meet_the_cats_content.paragraphs[1],
        "Nunito-Regular",
        18,
    )

    assert calls[3].args == (
        metadata.photo_caption,
        "Nunito-Italic",
        12,
    )

    for paragraph in [
        heading,
        paragraph_one,
        paragraph_two,
        caption,
    ]:
        paragraph.wrap.assert_called_once_with(
            540,
            720,
        )

    heading.drawOn.assert_called_once_with(
        canvas,
        36,
        pytest.approx(605.6),
    )

    canvas.drawImage.assert_called_once_with(
        mock_reader.return_value,
        36,
        pytest.approx(287.6),
        width=540,
        height=270,
    )

    caption.drawOn.assert_called_once_with(
        canvas,
        36,
        pytest.approx(265.2),
    )

    paragraph_one.drawOn.assert_called_once_with(
        canvas,
        36,
        pytest.approx(186),
    )

    paragraph_two.drawOn.assert_called_once_with(
        canvas,
        36,
        pytest.approx(150.4),
    )


def test_draw_meet_the_cats_page_without_photo(
    canvas,
    metadata,
    geometry,
    meet_the_cats_content,
):
    metadata.photo_caption = "An unused caption."

    heading = Mock()
    heading.wrap.return_value = (540, 36)

    paragraph_one = Mock()
    paragraph_one.wrap.return_value = (540, 43.2)

    paragraph_two = Mock()
    paragraph_two.wrap.return_value = (540, 21.6)

    with (
        patch("book_builder.page_layouts.create_centered_paragraph") as mock_create,
        patch("book_builder.page_layouts.prepare_grayscale_image") as mock_prepare,
    ):
        mock_create.side_effect = [
            heading,
            paragraph_one,
            paragraph_two,
        ]

        draw_meet_the_cats_page(
            canvas,
            metadata,
            geometry,
            meet_the_cats_content,
        )

    assert mock_create.call_count == 3

    mock_prepare.assert_not_called()
    canvas.drawImage.assert_not_called()

    heading.drawOn.assert_called_once_with(
        canvas,
        36,
        pytest.approx(441.4),
    )

    paragraph_one.drawOn.assert_called_once_with(
        canvas,
        36,
        pytest.approx(350.2),
    )

    paragraph_two.drawOn.assert_called_once_with(
        canvas,
        36,
        pytest.approx(314.6),
    )


def test_draw_meet_the_cats_page_without_caption(
    canvas,
    metadata,
    geometry,
    meet_the_cats_content,
    meet_the_cats_photo,
):
    metadata.photo_caption = None

    heading = Mock()
    heading.wrap.return_value = (540, 36)

    paragraph_one = Mock()
    paragraph_one.wrap.return_value = (540, 43.2)

    paragraph_two = Mock()
    paragraph_two.wrap.return_value = (540, 21.6)

    with Image.new("L", (600, 300)) as photo:
        with (
            patch("book_builder.page_layouts.create_centered_paragraph") as mock_create,
            patch("book_builder.page_layouts.prepare_grayscale_image") as mock_prepare,
            patch("book_builder.page_layouts.ImageReader"),
        ):
            mock_create.side_effect = [
                heading,
                paragraph_one,
                paragraph_two,
            ]

            mock_prepare.return_value = photo

            draw_meet_the_cats_page(
                canvas,
                metadata,
                geometry,
                meet_the_cats_content,
                meet_the_cats_photo,
            )

    assert mock_create.call_count == 3

    canvas.drawImage.assert_called_once()

    heading.drawOn.assert_called_once()
    paragraph_one.drawOn.assert_called_once()
    paragraph_two.drawOn.assert_called_once()


def test_meet_the_cats_content_overflow(
    canvas,
    metadata,
    geometry,
    meet_the_cats_content,
):
    paragraph = Mock()
    paragraph.wrap.return_value = (540, 300)

    with (
        patch("book_builder.page_layouts.create_centered_paragraph") as mock_create,
        patch("book_builder.page_layouts.prepare_grayscale_image") as mock_prepare,
    ):
        mock_create.return_value = paragraph

        with pytest.raises(
            ValueError,
            match=("Meet the Cats content exceeds the available page height"),
        ):
            draw_meet_the_cats_page(
                canvas,
                metadata,
                geometry,
                meet_the_cats_content,
            )

    paragraph.drawOn.assert_not_called()
    mock_prepare.assert_not_called()
    canvas.drawImage.assert_not_called()


def test_meet_the_cats_insufficient_photo_space(
    canvas,
    metadata,
    geometry,
    meet_the_cats_content,
    meet_the_cats_photo,
):
    metadata.photo_caption = None

    heading = Mock()
    heading.wrap.return_value = (540, 36)

    paragraph_one = Mock()
    paragraph_one.wrap.return_value = (540, 293)

    paragraph_two = Mock()
    paragraph_two.wrap.return_value = (540, 293)

    with (
        patch("book_builder.page_layouts.create_centered_paragraph") as mock_create,
        patch("book_builder.page_layouts.prepare_grayscale_image") as mock_prepare,
    ):
        mock_create.side_effect = [
            heading,
            paragraph_one,
            paragraph_two,
        ]

        with pytest.raises(
            ValueError,
            match=("Insufficient space for the Meet the Cats photo"),
        ):
            draw_meet_the_cats_page(
                canvas,
                metadata,
                geometry,
                meet_the_cats_content,
                meet_the_cats_photo,
            )

    mock_prepare.assert_not_called()

    heading.drawOn.assert_not_called()
    paragraph_one.drawOn.assert_not_called()
    paragraph_two.drawOn.assert_not_called()

    canvas.drawImage.assert_not_called()
