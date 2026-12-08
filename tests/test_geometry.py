from pathlib import Path

import pytest

from book_builder.geometry import PageGeometry
from book_builder.metadata import load_metadata


@pytest.fixture
def geometry():
    return PageGeometry(
        width=612,
        height=792,
        margin=36,
    )


def test_geometry_from_metadata():
    path = Path(__file__).parent / "fixtures" / "metadata.txt"
    metadata = load_metadata(path)

    geometry = PageGeometry.from_metadata(metadata)

    assert geometry.width == 612
    assert geometry.height == 792
    assert geometry.margin == 36


def test_page_size(geometry):
    assert geometry.page_size == (612, 792)


def test_content_dimensions(geometry):
    assert geometry.content_width == 540
    assert geometry.content_height == 720


def test_content_boundaries(geometry):
    assert geometry.left == 36
    assert geometry.right == 576
    assert geometry.bottom == 36
    assert geometry.top == 756


def test_page_center(geometry):
    assert geometry.center_x == 306
    assert geometry.center_y == 396


def test_alternative_page_dimensions():
    geometry = PageGeometry(
        width=432,
        height=648,
        margin=54,
    )

    assert geometry.page_size == (432, 648)
    assert geometry.content_width == 324
    assert geometry.content_height == 540
    assert geometry.left == 54
    assert geometry.right == 378
    assert geometry.bottom == 54
    assert geometry.top == 594
    assert geometry.center_x == 216
    assert geometry.center_y == 324
