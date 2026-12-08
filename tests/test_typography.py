from unittest.mock import patch

import pytest

from book_builder.typography import FONT_VARIANTS, register_fonts


def test_register_fonts(tmp_path):
    family_dir = tmp_path / "ExampleFont"
    family_dir.mkdir()

    for variant in FONT_VARIANTS:
        path = family_dir / f"ExampleFont-{variant}.ttf"
        path.touch()

    with (
        patch("book_builder.typography.TTFont") as mock_ttfont,
        patch("book_builder.typography.pdfmetrics.registerFont") as mock_register_font,
        patch(
            "book_builder.typography.pdfmetrics.registerFontFamily"
        ) as mock_register_family,
    ):
        register_fonts(tmp_path, "ExampleFont")

    assert mock_ttfont.call_count == 6
    assert mock_register_font.call_count == 6

    mock_ttfont.assert_any_call(
        "ExampleFont-Regular",
        str(family_dir / "ExampleFont-Regular.ttf"),
    )

    mock_register_family.assert_called_once_with(
        "ExampleFont",
        normal="ExampleFont-Regular",
        bold="ExampleFont-Bold",
        italic="ExampleFont-Italic",
        boldItalic="ExampleFont-BoldItalic",
    )


def test_missing_font_file(tmp_path):
    with pytest.raises(
        FileNotFoundError,
        match="Font file not found",
    ):
        register_fonts(tmp_path, "ExampleFont")
