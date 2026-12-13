from pathlib import Path

import pytest
from pydantic import ValidationError

from book_builder.metadata import (
    convert_metadata,
    load_metadata,
    normalize_key,
    parse_age_range,
    parse_bleed,
    parse_boolean,
    parse_key_value_pairs,
    parse_measurement,
    parse_page_numbers,
    parse_trim_size,
)
from book_builder.models import BookMetadata, IllustrationFormat


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Main Title", "main_title"),
        ("AI-Generated Text", "ai_generated_text"),
        ("ISBN", "isbn"),
        ("  Publication Year  ", "publication_year"),
    ],
)
def test_normalize_key(value, expected):
    assert normalize_key(value) == expected


def test_parse_key_value_pairs():
    text = """
    Main Title: A Magical Adventure
    Author: Thomas Brown

    # Printing configuration
    Total Page Count: 46
    """

    assert parse_key_value_pairs(text) == {
        "main_title": "A Magical Adventure",
        "author": "Thomas Brown",
        "total_page_count": "46",
    }


def test_parse_value_containing_colon():
    text = "Main Title: A Story: The Beginning"

    assert parse_key_value_pairs(text) == {
        "main_title": "A Story: The Beginning",
    }


def test_duplicate_metadata_key():
    text = "Author: Thomas Brown\nAuthor: Another Author"

    with pytest.raises(ValueError, match="Duplicate metadata key"):
        parse_key_value_pairs(text)


def test_invalid_metadata_line():
    with pytest.raises(ValueError, match="Invalid metadata"):
        parse_key_value_pairs("Invalid line")


def test_empty_metadata_key():
    with pytest.raises(ValueError, match="Empty metadata key"):
        parse_key_value_pairs(": Some value")


@pytest.mark.parametrize(
    "value",
    [
        "8.5 x 11 inches",
        "8.5 × 11 inches",
        "8.5 X 11 inches",
    ],
)
def test_parse_trim_size(value):
    assert parse_trim_size(value) == {
        "width": 8.5,
        "height": 11.0,
    }


def test_invalid_trim_size():
    with pytest.raises(ValueError, match="Invalid trim size"):
        parse_trim_size("8.5 x 11 cm")


@pytest.mark.parametrize("value", ["6-8", "6–8", "6—8"])
def test_parse_age_range(value):
    assert parse_age_range(value) == {
        "minimum": 6,
        "maximum": 8,
    }


def test_invalid_age_range():
    with pytest.raises(ValueError, match="Invalid age range"):
        parse_age_range("young children")


@pytest.mark.parametrize(
    ("value", "unit", "expected"),
    [
        ("22 pt", "pt", 22.0),
        ("0.5 inches", "inches", 0.5),
    ],
)
def test_parse_measurement(value, unit, expected):
    assert parse_measurement(value, unit) == expected


def test_invalid_measurement():
    with pytest.raises(ValueError, match="Invalid measurement"):
        parse_measurement("22 cm", "pt")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Yes", True),
        ("No", False),
        ("True", True),
        ("False", False),
    ],
)
def test_parse_boolean(value, expected):
    assert parse_boolean(value) is expected


def test_invalid_boolean():
    with pytest.raises(ValueError, match="Invalid boolean"):
        parse_boolean("Maybe")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Bleed", True),
        ("No Bleed", False),
    ],
)
def test_parse_bleed(value, expected):
    assert parse_bleed(value) is expected


def test_invalid_bleed():
    with pytest.raises(ValueError, match="Invalid bleed"):
        parse_bleed("Unknown")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("None", False),
        ("Yes", True),
        ("No", False),
    ],
)
def test_parse_page_numbers(value, expected):
    assert parse_page_numbers(value) is expected


def test_load_metadata():
    path = Path(__file__).parent / "fixtures" / "metadata.txt"

    metadata = load_metadata(path)

    assert isinstance(metadata, BookMetadata)
    assert metadata.main_title == "The Enchanted Forest"
    assert metadata.author == "Example Author"
    assert metadata.publication_year == 2026
    assert metadata.series_number == 1
    assert metadata.trim_size.width == 8.5
    assert metadata.trim_size.height == 11.0
    assert metadata.target_age.minimum == 6
    assert metadata.target_age.maximum == 8
    assert metadata.story_font_size == 22.0
    assert metadata.margins == 0.5
    assert metadata.total_page_count == 46
    assert metadata.story_page_count == 20
    assert metadata.bleed is False
    assert metadata.page_numbers is False
    assert metadata.illustration_directory == "illustrations"
    assert metadata.illustration_format is IllustrationFormat.PNG
    assert metadata.ai_generated_text is True
    assert metadata.ai_generated_illustrations is True
    assert metadata.isbn is None
    assert metadata.title_illustration == "TitleIllustration.png"
    assert metadata.meet_the_cats_photo == "MeetTheCats.png"
    assert metadata.photo_caption == "Two cats sitting together."


def test_convert_title_page_title():
    raw_data = {
        "title_page_title": "The Enchanted\\nForest",
    }

    result = convert_metadata(raw_data)

    assert result["title_page_title"] == ("The Enchanted\\nForest")


def test_convert_empty_title_page_title():
    raw_data = {
        "title_page_title": "",
    }

    result = convert_metadata(raw_data)

    assert result["title_page_title"] is None


def test_load_metadata_photo_enhancement(tmp_path):
    fixture_path = Path(__file__).parent / "fixtures" / "metadata.txt"

    text = fixture_path.read_text(encoding="utf-8")

    text += "\nPhoto Brightness: 1.2\nPhoto Contrast: 0.95\n"

    metadata_path = tmp_path / "metadata.txt"

    metadata_path.write_text(text, encoding="utf-8")

    metadata = load_metadata(metadata_path)

    assert metadata.photo_brightness == 1.2
    assert metadata.photo_contrast == 0.95

    assert isinstance(metadata.photo_brightness, float)
    assert isinstance(metadata.photo_contrast, float)


@pytest.mark.parametrize(
    "field_name",
    [
        "Photo Brightness",
        "Photo Contrast",
    ],
)
def test_load_metadata_invalid_photo_enhancement(
    tmp_path,
    field_name,
):
    fixture_path = Path(__file__).parent / "fixtures" / "metadata.txt"

    text = fixture_path.read_text(encoding="utf-8")
    text += f"\n{field_name}: invalid\n"

    metadata_path = tmp_path / "metadata.txt"

    metadata_path.write_text(text, encoding="utf-8")

    with pytest.raises(ValueError):
        load_metadata(metadata_path)


@pytest.mark.parametrize(
    ("format_value", "expected"),
    [
        ("SVG", IllustrationFormat.SVG),
        ("svg", IllustrationFormat.SVG),
        ("Svg", IllustrationFormat.SVG),
        ("PNG", IllustrationFormat.PNG),
    ],
)
def test_load_metadata_illustration_configuration(
    tmp_path,
    format_value,
    expected,
):
    fixture_path = Path(__file__).parent / "fixtures" / "metadata.txt"

    text = fixture_path.read_text(encoding="utf-8")

    text += (
        "\nIllustration Directory: artwork/story\n"
        f"Illustration Format: {format_value}\n"
    )

    metadata_path = tmp_path / "metadata.txt"

    metadata_path.write_text(text, encoding="utf-8")

    metadata = load_metadata(metadata_path)

    assert metadata.illustration_directory == "artwork/story"
    assert metadata.illustration_format is expected


def test_load_metadata_invalid_illustration_format(tmp_path):
    fixture_path = Path(__file__).parent / "fixtures" / "metadata.txt"

    text = fixture_path.read_text(encoding="utf-8")
    text += "\nIllustration Format: TIFF\n"

    metadata_path = tmp_path / "metadata.txt"

    metadata_path.write_text(text, encoding="utf-8")

    with pytest.raises(ValidationError) as exc_info:
        load_metadata(metadata_path)

    assert any(
        error["loc"] == ("illustration_format",) and error["type"] == "enum"
        for error in exc_info.value.errors()
    )


def test_load_metadata_svg_title_illustration(tmp_path):
    fixture_path = Path(__file__).parent / "fixtures" / "metadata.txt"

    text = fixture_path.read_text(encoding="utf-8")

    text = text.replace(
        "Title Illustration: TitleIllustration.png",
        "Title Illustration: TitleIllustration.svg",
    )

    metadata_path = tmp_path / "metadata.txt"

    metadata_path.write_text(text, encoding="utf-8")

    metadata = load_metadata(metadata_path)

    assert metadata.title_illustration == "TitleIllustration.svg"
    assert metadata.illustration_format is IllustrationFormat.PNG
    assert metadata.meet_the_cats_photo == "MeetTheCats.png"
