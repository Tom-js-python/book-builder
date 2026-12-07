from pathlib import Path

import pytest
from pydantic import ValidationError

from book_builder.metadata import load_metadata
from book_builder.models import AgeRange, BookMetadata, TrimSize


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
