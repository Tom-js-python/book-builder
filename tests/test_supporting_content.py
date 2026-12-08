from pathlib import Path

import pytest
from pydantic import ValidationError

from book_builder.metadata import load_metadata
from book_builder.models import SupportingContent
from book_builder.supporting_content import (
    load_supporting_content,
    load_supporting_directory,
    parse_supporting_content,
    substitute_metadata,
)


@pytest.fixture
def metadata():
    path = Path(__file__).parent / "fixtures" / "metadata.txt"
    return load_metadata(path)


def test_substitute_metadata(metadata):
    text = "${main_title} by ${author}, published in ${publication_year}."

    result = substitute_metadata(text, metadata)

    assert result == ("The Enchanted Forest by Example Author, published in 2026.")


def test_substitute_missing_isbn(metadata):
    result = substitute_metadata("ISBN: ${isbn}", metadata)

    assert result == "ISBN: TBD"


def test_substitute_existing_isbn(metadata):
    metadata.isbn = "9781234567897"

    result = substitute_metadata("ISBN: ${isbn}", metadata)

    assert result == "ISBN: 9781234567897"


def test_unknown_placeholder(metadata):
    with pytest.raises(
        ValueError,
        match="Unknown metadata placeholder: unknown",
    ):
        substitute_metadata("${unknown}", metadata)


def test_substitute_without_placeholders(metadata):
    text = "This document contains no placeholders."

    assert substitute_metadata(text, metadata) == text


def test_literal_dollar_sign(metadata):
    result = substitute_metadata("Price: $$10", metadata)

    assert result == "Price: $10"


def test_parse_supporting_content():
    text = """
    # About the Author

    This is the first paragraph.

    This is the second paragraph.
    """

    content = parse_supporting_content(text)

    assert isinstance(content, SupportingContent)
    assert content.heading == "About the Author"
    assert content.paragraphs == [
        "This is the first paragraph.",
        "This is the second paragraph.",
    ]


def test_multiline_paragraph():
    text = """
    # About the Author

    This paragraph spans
    several lines in the
    original document.
    """

    content = parse_supporting_content(text)

    assert content.paragraphs == [
        "This paragraph spans several lines in the original document."
    ]


def test_multiple_blank_lines():
    text = "# Heading\n\nFirst paragraph.\n\n\n\nSecond paragraph."

    content = parse_supporting_content(text)

    assert content.paragraphs == [
        "First paragraph.",
        "Second paragraph.",
    ]


@pytest.mark.parametrize("text", ["", "   ", "\n\n"])
def test_empty_supporting_content(text):
    with pytest.raises(
        ValueError,
        match="Supporting content is empty",
    ):
        parse_supporting_content(text)


def test_missing_heading_marker():
    text = "About the Author\n\nSome content."

    with pytest.raises(
        ValueError,
        match="Supporting content must begin",
    ):
        parse_supporting_content(text)


def test_missing_paragraphs():
    with pytest.raises(ValidationError):
        parse_supporting_content("# About the Author")


def test_load_supporting_content(metadata):
    path = Path(__file__).parent / "fixtures" / "copyright.txt"

    content = load_supporting_content(path, metadata)

    assert content.heading == "The Enchanted Forest"

    assert content.paragraphs == [
        "First edition, 2026",
        "Created by Example Author",
        "Copyright © 2026 Example Author.",
        "ISBN: TBD",
        "Independently published.",
    ]


def test_missing_supporting_content_file(tmp_path, metadata):
    path = tmp_path / "missing.txt"

    with pytest.raises(FileNotFoundError):
        load_supporting_content(path, metadata)


def test_load_supporting_directory(tmp_path, metadata):
    (tmp_path / "copyright.txt").write_text(
        "# ${main_title}\n\nCreated by ${author}",
        encoding="utf-8",
    )

    (tmp_path / "Dedication.txt").write_text(
        "# Dedication\n\nFor all adventurous cats.",
        encoding="utf-8",
    )

    content = load_supporting_directory(tmp_path, metadata)

    assert set(content) == {"copyright", "Dedication"}

    assert content["copyright"].heading == ("The Enchanted Forest")

    assert content["copyright"].paragraphs == [
        "Created by Example Author",
    ]

    assert content["Dedication"].heading == "Dedication"


def test_missing_supporting_directory(tmp_path, metadata):
    directory = tmp_path / "missing"

    assert load_supporting_directory(directory, metadata) == {}


def test_empty_supporting_directory(tmp_path, metadata):
    assert load_supporting_directory(tmp_path, metadata) == {}


def test_ignore_non_text_files(tmp_path, metadata):
    (tmp_path / "image.png").write_bytes(b"example")
    (tmp_path / "notes.md").write_text(
        "Some notes.",
        encoding="utf-8",
    )

    assert load_supporting_directory(tmp_path, metadata) == {}


def test_ignore_text_named_directory(tmp_path, metadata):
    (tmp_path / "example.txt").mkdir()

    assert load_supporting_directory(tmp_path, metadata) == {}


def test_supporting_directory_is_file(tmp_path, metadata):
    path = tmp_path / "example.txt"
    path.write_text("Some text.", encoding="utf-8")

    with pytest.raises(NotADirectoryError):
        load_supporting_directory(path, metadata)


def test_invalid_supporting_document(tmp_path, metadata):
    (tmp_path / "invalid.txt").write_text(
        "Missing heading marker.",
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Supporting content must begin",
    ):
        load_supporting_directory(tmp_path, metadata)
