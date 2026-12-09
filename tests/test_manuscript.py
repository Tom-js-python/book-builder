from pathlib import Path

import pytest
from pydantic import ValidationError

from book_builder.manuscript import (
    load_manuscript,
    parse_manuscript,
)
from book_builder.models import Manuscript


def test_parse_single_page():
    text = """
    A Magical Adventure

    Page: 1
    Story text: Two cats went on an adventure.
    Illustration: Two cats walking along a path.
    """

    manuscript = parse_manuscript(text)

    assert manuscript.title == "A Magical Adventure"
    assert manuscript.page_count == 1
    assert manuscript.pages[0].page_number == 1
    assert manuscript.pages[0].story_text == ("Two cats went on an adventure.")
    assert manuscript.pages[0].illustration_description == (
        "Two cats walking along a path."
    )


def test_load_manuscript():
    path = Path(__file__).parent / "fixtures" / "story.txt"

    manuscript = load_manuscript(path)

    assert isinstance(manuscript, Manuscript)
    assert manuscript.title == "The Enchanted Forest"
    assert manuscript.page_count == 3

    assert manuscript.pages[1].story_text == (
        "“Let's explore the forest!” said one of the cats. "
        "They hurried towards the trees."
    )

    assert manuscript.pages[1].illustration_description == (
        "A winding path through the forest. "
        "Tall trees and unusual flowers surround the path."
    )

    assert manuscript.pages[-1].page_number == 3


def test_empty_manuscript():
    with pytest.raises(ValidationError):
        parse_manuscript("")


def test_manuscript_without_pages():
    with pytest.raises(ValidationError):
        parse_manuscript("A Magical Adventure")


def test_invalid_page_number():
    text = """
    A Magical Adventure
    Page: one
    Story text: Some text.
    Illustration: Some illustration.
    """

    with pytest.raises(ValueError, match="Invalid page number"):
        parse_manuscript(text)


def test_story_text_before_page_number():
    text = """
    A Magical Adventure
    Story text: Some text.
    """

    with pytest.raises(
        ValueError,
        match="Unexpected story text",
    ):
        parse_manuscript(text)


def test_duplicate_story_text_marker():
    text = """
    A Magical Adventure
    Page: 1
    Story text: Some text.
    Story text: More text.
    Illustration: Some illustration.
    """

    with pytest.raises(
        ValueError,
        match="Unexpected story text",
    ):
        parse_manuscript(text)


def test_illustration_before_story_text():
    text = """
    A Magical Adventure
    Page: 1
    Illustration: Some illustration.
    """

    with pytest.raises(
        ValueError,
        match="Unexpected illustration",
    ):
        parse_manuscript(text)


def test_duplicate_illustration_marker():
    text = """
    A Magical Adventure
    Page: 1
    Story text: Some text.
    Illustration: Some illustration.
    Illustration: Another illustration.
    """

    with pytest.raises(
        ValueError,
        match="Unexpected illustration",
    ):
        parse_manuscript(text)


def test_unexpected_content():
    text = """
    A Magical Adventure
    Page: 1
    Unexpected content.
    """

    with pytest.raises(
        ValueError,
        match="Unexpected content",
    ):
        parse_manuscript(text)


def test_missing_story_text():
    text = """
    A Magical Adventure
    Page: 1
    Story text:
    Illustration: Some illustration.
    """

    with pytest.raises(ValidationError):
        parse_manuscript(text)


def test_missing_illustration():
    text = """
    A Magical Adventure
    Page: 1
    Story text: Some text.
    """

    with pytest.raises(ValidationError):
        parse_manuscript(text)


@pytest.mark.parametrize(
    "second_page_number",
    [1, 3],
)
def test_invalid_page_sequence(second_page_number):
    text = f"""
    A Magical Adventure

    Page: 1
    Story text: First page.
    Illustration: First illustration.

    Page: {second_page_number}
    Story text: Second page.
    Illustration: Second illustration.
    """

    with pytest.raises(
        ValidationError,
        match="Expected page",
    ):
        parse_manuscript(text)


def test_content_containing_colons():
    text = """
    A Magical Adventure

    Page: 1
    Story text: The owl said: follow the fireflies.
    Illustration: Two cats: one large and one small.
    """

    manuscript = parse_manuscript(text)

    assert manuscript.pages[0].story_text == ("The owl said: follow the fireflies.")
    assert manuscript.pages[0].illustration_description == (
        "Two cats: one large and one small."
    )


def test_parse_manuscript_preserves_intentional_line_breaks():
    text = (
        "The Enchanted Forest\n\n"
        "Page: 1\n"
        "Story text: Two little cats\\nlived beside a forest.\n"
        "Illustration: Two cats looking towards a forest.\n"
    )

    manuscript = parse_manuscript(text)

    page = manuscript.pages[0]

    assert page.story_text == ("Two little cats\\nlived beside a forest.")

    assert page.display_text == ("Two little cats\nlived beside a forest.")
