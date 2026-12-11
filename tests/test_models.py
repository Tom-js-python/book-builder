from pathlib import Path

import pytest
from pydantic import ValidationError

from book_builder.metadata import load_metadata
from book_builder.models import (
    AgeRange,
    BookMetadata,
    IllustrationFormat,
    Manuscript,
    StoryPage,
    SupportingContent,
    TrimSize,
)


def test_valid_trim_size():
    trim_size = TrimSize(width=8.5, height=11)

    assert trim_size.width == 8.5
    assert trim_size.height == 11


@pytest.mark.parametrize(
    ("width", "height"),
    [
        (0, 11),
        (-8.5, 11),
        (8.5, 0),
        (8.5, -11),
    ],
)
def test_invalid_trim_size(width, height):
    with pytest.raises(ValidationError):
        TrimSize(width=width, height=height)


def test_valid_age_range():
    age_range = AgeRange(minimum=6, maximum=8)

    assert age_range.minimum == 6
    assert age_range.maximum == 8


def test_age_range_with_same_minimum_and_maximum():
    age_range = AgeRange(minimum=7, maximum=7)

    assert age_range.minimum == age_range.maximum


def test_reversed_age_range():
    with pytest.raises(
        ValidationError,
        match="Maximum age must not be less than minimum age",
    ):
        AgeRange(minimum=8, maximum=6)


def test_negative_age():
    with pytest.raises(ValidationError):
        AgeRange(minimum=-1, maximum=8)


@pytest.fixture
def valid_metadata_data():
    path = Path(__file__).parent / "fixtures" / "metadata.txt"
    return load_metadata(path).model_dump()


def test_story_page_count_exceeds_total(valid_metadata_data):
    valid_metadata_data["story_page_count"] = 47

    with pytest.raises(
        ValidationError,
        match="Story page count cannot exceed total page count",
    ):
        BookMetadata.model_validate(valid_metadata_data)


def test_margins_leave_insufficient_space(valid_metadata_data):
    valid_metadata_data["margins"] = 4.25

    with pytest.raises(
        ValidationError,
        match="Margins leave insufficient space",
    ):
        BookMetadata.model_validate(valid_metadata_data)


def test_illustration_configuration_defaults(valid_metadata_data):
    valid_metadata_data.pop("illustration_directory")
    valid_metadata_data.pop("illustration_format")

    metadata = BookMetadata.model_validate(valid_metadata_data)

    assert metadata.illustration_directory == "illustrations"
    assert metadata.illustration_format is IllustrationFormat.PNG


def test_svg_illustration_configuration(valid_metadata_data):
    valid_metadata_data["illustration_directory"] = "illustrations_vector"
    valid_metadata_data["illustration_format"] = "svg"

    metadata = BookMetadata.model_validate(valid_metadata_data)

    assert metadata.illustration_directory == "illustrations_vector"
    assert metadata.illustration_format is IllustrationFormat.SVG


def test_invalid_illustration_format(valid_metadata_data):
    valid_metadata_data["illustration_format"] = "tiff"

    with pytest.raises(ValidationError) as exc_info:
        BookMetadata.model_validate(valid_metadata_data)

    assert any(
        error["loc"] == ("illustration_format",) and error["type"] == "enum"
        for error in exc_info.value.errors()
    )


@pytest.mark.parametrize(
    ("directory", "expected"),
    [
        ("illustrations_vector", "illustrations_vector"),
        ("artwork/story", "artwork/story"),
        ("  illustrations_vector  ", "illustrations_vector"),
    ],
)
def test_valid_illustration_directory(
    valid_metadata_data,
    directory,
    expected,
):
    valid_metadata_data["illustration_directory"] = directory

    metadata = BookMetadata.model_validate(valid_metadata_data)

    assert metadata.illustration_directory == expected


@pytest.mark.parametrize(
    "directory",
    [
        "",
        "   ",
        "/illustrations",
        "../illustrations",
        "artwork/../illustrations",
    ],
)
def test_invalid_illustration_directory(
    valid_metadata_data,
    directory,
):
    valid_metadata_data["illustration_directory"] = directory

    with pytest.raises(ValidationError) as exc_info:
        BookMetadata.model_validate(valid_metadata_data)

    assert any(
        error["loc"] == ("illustration_directory",) for error in exc_info.value.errors()
    )


@pytest.fixture
def valid_story_page():
    return StoryPage(
        page_number=1,
        story_text="Two cats lived beside a forest.",
        illustration_description="Two cats beside a forest.",
    )


def test_valid_story_page(valid_story_page):
    assert valid_story_page.page_number == 1
    assert valid_story_page.story_text == ("Two cats lived beside a forest.")
    assert valid_story_page.illustration_description == ("Two cats beside a forest.")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("page_number", 0),
        ("page_number", -1),
        ("story_text", ""),
        ("story_text", "   "),
        ("illustration_description", ""),
        ("illustration_description", "   "),
    ],
)
def test_invalid_story_page(valid_story_page, field, value):
    data = valid_story_page.model_dump()
    data[field] = value

    with pytest.raises(ValidationError):
        StoryPage.model_validate(data)


def test_valid_manuscript(valid_story_page):
    manuscript = Manuscript(
        title="The Enchanted Forest",
        pages=[valid_story_page],
    )

    assert manuscript.title == "The Enchanted Forest"
    assert manuscript.page_count == 1


def test_empty_manuscript():
    with pytest.raises(ValidationError):
        Manuscript(
            title="The Enchanted Forest",
            pages=[],
        )


def test_empty_manuscript_title(valid_story_page):
    with pytest.raises(ValidationError):
        Manuscript(
            title="",
            pages=[valid_story_page],
        )


@pytest.mark.parametrize(
    "page_numbers",
    [
        [2, 3, 4],
        [1, 2, 2],
        [1, 2, 4],
        [1, 3, 2],
    ],
)
def test_invalid_page_sequence(page_numbers):
    pages = [
        StoryPage(
            page_number=number,
            story_text="Some story text.",
            illustration_description="Some illustration.",
        )
        for number in page_numbers
    ]

    with pytest.raises(ValidationError, match="Expected page"):
        Manuscript(
            title="The Enchanted Forest",
            pages=pages,
        )


def test_multiple_story_pages():
    pages = [
        StoryPage(
            page_number=number,
            story_text=f"Story text for page {number}.",
            illustration_description=f"Illustration for page {number}.",
        )
        for number in range(1, 4)
    ]

    manuscript = Manuscript(
        title="The Enchanted Forest",
        pages=pages,
    )

    assert manuscript.page_count == 3
    assert manuscript.pages[0].page_number == 1
    assert manuscript.pages[-1].page_number == 3


def test_valid_supporting_content():
    content = SupportingContent(
        heading="About the Author",
        paragraphs=[
            "This is the first paragraph.",
            "This is the second paragraph.",
        ],
    )

    assert content.heading == "About the Author"
    assert len(content.paragraphs) == 2


@pytest.mark.parametrize("heading", ["", "   "])
def test_empty_supporting_content_heading(heading):
    with pytest.raises(ValidationError):
        SupportingContent(
            heading=heading,
            paragraphs=["Some content."],
        )


def test_supporting_content_without_paragraphs():
    with pytest.raises(ValidationError):
        SupportingContent(
            heading="About the Author",
            paragraphs=[],
        )


@pytest.mark.parametrize("paragraph", ["", "   "])
def test_empty_supporting_content_paragraph(paragraph):
    with pytest.raises(
        ValidationError,
        match="Paragraphs must not be empty",
    ):
        SupportingContent(
            heading="About the Author",
            paragraphs=["Some content.", paragraph],
        )


def test_display_title_default(valid_metadata_data):
    metadata = BookMetadata.model_validate(valid_metadata_data)

    assert metadata.display_title == metadata.main_title


def test_display_title_with_line_break(valid_metadata_data):
    valid_metadata_data["title_page_title"] = "The Enchanted\\nForest"

    metadata = BookMetadata.model_validate(valid_metadata_data)

    assert metadata.display_title == "The Enchanted\nForest"


def test_display_title_without_line_break(valid_metadata_data):
    valid_metadata_data["title_page_title"] = "The Enchanted Forest"

    metadata = BookMetadata.model_validate(valid_metadata_data)

    assert metadata.display_title == "The Enchanted Forest"


def test_mismatched_title_page_title(valid_metadata_data):
    valid_metadata_data["title_page_title"] = "A Different\\nTitle"

    with pytest.raises(
        ValidationError,
        match="Title page title must match the main title",
    ):
        BookMetadata.model_validate(valid_metadata_data)


@pytest.mark.parametrize(
    ("story_text", "expected"),
    [
        (
            "The cats watched the stars.",
            "The cats watched the stars.",
        ),
        (
            "The cats watched\\nthe stars.",
            "The cats watched\nthe stars.",
        ),
        (
            "First line.\\nSecond line.\\nThird line.",
            "First line.\nSecond line.\nThird line.",
        ),
    ],
)
def test_story_page_display_text(story_text, expected):
    page = StoryPage(
        page_number=1,
        story_text=story_text,
        illustration_description="Two cats watching stars.",
    )

    assert page.display_text == expected
    assert page.story_text == story_text


def test_photo_enhancement_defaults():
    metadata = load_metadata(Path(__file__).parent / "fixtures" / "metadata.txt")

    assert metadata.photo_brightness == 1.0
    assert metadata.photo_contrast == 1.0


def test_custom_photo_enhancement_values():
    metadata = load_metadata(Path(__file__).parent / "fixtures" / "metadata.txt")

    data = metadata.model_dump()

    data["photo_brightness"] = 1.2
    data["photo_contrast"] = 0.95

    updated_metadata = BookMetadata.model_validate(data)

    assert updated_metadata.photo_brightness == 1.2
    assert updated_metadata.photo_contrast == 0.95


@pytest.mark.parametrize(
    ("field_name", "value"),
    [
        ("photo_brightness", 0),
        ("photo_brightness", -0.5),
        ("photo_contrast", 0),
        ("photo_contrast", -0.5),
    ],
)
def test_invalid_photo_enhancement_values(
    field_name,
    value,
):
    metadata = load_metadata(Path(__file__).parent / "fixtures" / "metadata.txt")

    data = metadata.model_dump()
    data[field_name] = value

    with pytest.raises(ValidationError) as exc_info:
        BookMetadata.model_validate(data)

    assert any(
        error["loc"] == (field_name,) and error["type"] == "greater_than"
        for error in exc_info.value.errors()
    )
