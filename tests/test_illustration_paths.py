from pathlib import Path

import pytest

from book_builder.illustration_paths import get_story_illustration_path
from book_builder.metadata import load_metadata
from book_builder.models import IllustrationFormat


@pytest.fixture
def metadata():
    path = Path(__file__).parent / "fixtures" / "metadata.txt"
    return load_metadata(path)


@pytest.mark.parametrize(
    ("page_number", "expected_filename"),
    [
        (1, "Image01.png"),
        (9, "Image09.png"),
        (10, "Image10.png"),
        (99, "Image99.png"),
        (100, "Image100.png"),
    ],
)
def test_default_story_illustration_path(
    tmp_path,
    metadata,
    page_number,
    expected_filename,
):
    path = get_story_illustration_path(
        book_dir=tmp_path,
        metadata=metadata,
        page_number=page_number,
    )

    assert path == tmp_path / "illustrations" / expected_filename


def test_svg_story_illustration_path(tmp_path, metadata):
    metadata.illustration_directory = "illustrations_vector"
    metadata.illustration_format = IllustrationFormat.SVG

    path = get_story_illustration_path(
        book_dir=tmp_path,
        metadata=metadata,
        page_number=1,
    )

    assert path == tmp_path / "illustrations_vector" / "Image01.svg"


def test_custom_illustration_directory(tmp_path, metadata):
    metadata.illustration_directory = "artwork/story"

    path = get_story_illustration_path(
        book_dir=tmp_path,
        metadata=metadata,
        page_number=2,
    )

    assert path == tmp_path / "artwork" / "story" / "Image02.png"


def test_svg_in_default_illustration_directory(tmp_path, metadata):
    metadata.illustration_format = IllustrationFormat.SVG

    path = get_story_illustration_path(
        book_dir=tmp_path,
        metadata=metadata,
        page_number=3,
    )

    assert path == tmp_path / "illustrations" / "Image03.svg"


def test_story_illustration_path_does_not_require_existing_file(
    tmp_path,
    metadata,
):
    path = get_story_illustration_path(
        book_dir=tmp_path,
        metadata=metadata,
        page_number=1,
    )

    assert path == tmp_path / "illustrations" / "Image01.png"
    assert not path.exists()
    assert not path.parent.exists()


@pytest.mark.parametrize("page_number", [0, -1])
def test_invalid_story_illustration_page_number(
    tmp_path,
    metadata,
    page_number,
):
    with pytest.raises(
        ValueError,
        match="Story page number must be positive",
    ):
        get_story_illustration_path(
            book_dir=tmp_path,
            metadata=metadata,
            page_number=page_number,
        )
