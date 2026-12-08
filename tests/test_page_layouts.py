from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from reportlab.lib.enums import TA_CENTER

from book_builder.geometry import PageGeometry
from book_builder.image_processing import ImagePlacement
from book_builder.metadata import load_metadata
from book_builder.page_layouts import (
    draw_centered_paragraph,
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
