from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from book_builder.manuscript import load_manuscript
from book_builder.metadata import load_metadata
from book_builder.models import (
    Book,
    IllustrationFormat,
    SupportingContent,
)
from book_builder.typography import FONT_VARIANTS
from book_builder.validation import (
    BookValidationError,
    ValidationIssue,
    ValidationResult,
    ValidationSeverity,
    calculate_expected_page_count,
    validate_book,
    validate_book_assets,
    validate_book_configuration,
    validate_font_files,
)


@pytest.fixture
def book():
    fixtures_dir = Path(__file__).parent / "fixtures"

    metadata = load_metadata(fixtures_dir / "metadata.txt")

    manuscript = load_manuscript(fixtures_dir / "story.txt")

    metadata = metadata.model_copy(
        update={
            "story_page_count": manuscript.page_count,
            "total_page_count": 8,
        }
    )

    return Book(
        metadata=metadata,
        manuscript=manuscript,
    )


@pytest.fixture
def supporting_content():
    return SupportingContent(
        heading="Example Heading",
        paragraphs=["Example supporting content."],
    )


@pytest.fixture
def valid_book(book, supporting_content):
    book.frontmatter["copyright"] = supporting_content
    book.metadata.isbn = "9781234567897"

    return book


@pytest.fixture
def book_dir(tmp_path):
    directory = tmp_path / "book"

    for name in (
        "illustrations",
        "frontmatter",
        "backmatter",
    ):
        (directory / name).mkdir(parents=True)

    return directory


@pytest.fixture
def book_with_assets(valid_book, book_dir):
    metadata = valid_book.metadata

    for story_page in valid_book.manuscript.pages:
        illustration_path = (
            book_dir / "illustrations" / f"Image{story_page.page_number:02d}.png"
        )

        illustration_path.touch()

    if metadata.title_illustration:
        (book_dir / "frontmatter" / metadata.title_illustration).touch()

    return valid_book


@pytest.fixture
def fonts_dir(tmp_path, valid_book):
    directory = tmp_path / "fonts"
    font_family = valid_book.metadata.interior_font

    family_dir = directory / font_family
    family_dir.mkdir(parents=True)

    for variant in FONT_VARIANTS:
        font_path = family_dir / f"{font_family}-{variant}.ttf"

        font_path.touch()

    return directory


@pytest.mark.parametrize(
    ("printing", "backmatter_names", "expected"),
    [
        ("Single-Sided", [], 8),
        ("Single-Sided", ["MeetTheCats"], 10),
        ("Single-Sided", ["DrawYourOwnAdventure"], 10),
        (
            "Single-Sided",
            ["MeetTheCats", "DrawYourOwnAdventure"],
            12,
        ),
        ("Double-Sided", [], 5),
        ("Double-Sided", ["MeetTheCats"], 6),
        ("Double-Sided", ["DrawYourOwnAdventure"], 6),
        (
            "Double-Sided",
            ["MeetTheCats", "DrawYourOwnAdventure"],
            7,
        ),
    ],
)
def test_calculate_expected_page_count(
    book,
    supporting_content,
    printing,
    backmatter_names,
    expected,
):
    book.metadata.illustration_printing = printing

    book.backmatter = {name: supporting_content for name in backmatter_names}

    assert calculate_expected_page_count(book) == expected


@pytest.mark.parametrize(
    ("printing", "expected"),
    [
        ("single-sided", 8),
        ("SINGLE-SIDED", 8),
        ("  Single-Sided  ", 8),
        ("double-sided", 5),
        ("DOUBLE-SIDED", 5),
        ("  Double-Sided  ", 5),
    ],
)
def test_calculate_page_count_normalizes_printing(
    book,
    printing,
    expected,
):
    book.metadata.illustration_printing = printing

    assert calculate_expected_page_count(book) == expected


@pytest.mark.parametrize(
    "printing",
    [
        "",
        "Unknown",
        "Single Sided",
        "Double Sided",
        "Triple-Sided",
    ],
)
def test_calculate_page_count_invalid_printing(
    book,
    printing,
):
    book.metadata.illustration_printing = printing

    with pytest.raises(
        ValueError,
        match=("Unsupported illustration printing configuration"),
    ):
        calculate_expected_page_count(book)


def test_calculate_page_count_ignores_unknown_backmatter(
    book,
    supporting_content,
):
    book.backmatter = {
        "MeetTheCats": supporting_content,
        "DrawYourOwnAdventure": supporting_content,
        "AdditionalNotes": supporting_content,
    }

    assert calculate_expected_page_count(book) == 12


def test_calculate_page_count_ignores_declared_total(book):
    book.metadata.total_page_count = 100

    assert calculate_expected_page_count(book) == 8


def test_validation_severity_values():
    assert ValidationSeverity.ERROR.value == "error"
    assert ValidationSeverity.WARNING.value == "warning"

    assert str(ValidationSeverity.ERROR) == "error"
    assert str(ValidationSeverity.WARNING) == "warning"


def test_validation_issue():
    issue = ValidationIssue(
        severity=ValidationSeverity.ERROR,
        message="Missing illustration.",
    )

    assert issue.severity == ValidationSeverity.ERROR
    assert issue.message == "Missing illustration."


def test_validation_issue_is_immutable():
    issue = ValidationIssue(
        severity=ValidationSeverity.ERROR,
        message="Missing illustration.",
    )

    with pytest.raises(FrozenInstanceError):
        issue.message = "Different message."


def test_empty_validation_result():
    result = ValidationResult()

    assert result.issues == []
    assert result.errors == []
    assert result.warnings == []
    assert result.is_valid is True


def test_validation_result_add_error():
    result = ValidationResult()

    result.add_error("Missing illustration.")

    expected = ValidationIssue(
        severity=ValidationSeverity.ERROR,
        message="Missing illustration.",
    )

    assert result.issues == [expected]
    assert result.errors == [expected]
    assert result.warnings == []
    assert result.is_valid is False


def test_validation_result_add_warning():
    result = ValidationResult()

    result.add_warning("ISBN not yet assigned.")

    expected = ValidationIssue(
        severity=ValidationSeverity.WARNING,
        message="ISBN not yet assigned.",
    )

    assert result.issues == [expected]
    assert result.errors == []
    assert result.warnings == [expected]
    assert result.is_valid is True


def test_validation_result_multiple_issues():
    result = ValidationResult()

    result.add_warning("ISBN not yet assigned.")
    result.add_error("Missing illustration.")
    result.add_warning("Image resolution below 300 PPI.")
    result.add_error("Missing font.")

    assert len(result.issues) == 4
    assert len(result.errors) == 2
    assert len(result.warnings) == 2
    assert result.is_valid is False

    assert [issue.message for issue in result.issues] == [
        "ISBN not yet assigned.",
        "Missing illustration.",
        "Image resolution below 300 PPI.",
        "Missing font.",
    ]

    assert [issue.message for issue in result.errors] == [
        "Missing illustration.",
        "Missing font.",
    ]

    assert [issue.message for issue in result.warnings] == [
        "ISBN not yet assigned.",
        "Image resolution below 300 PPI.",
    ]


def test_validation_results_are_independent():
    first = ValidationResult()
    second = ValidationResult()

    first.add_error("Missing illustration.")
    second.add_warning("ISBN not yet assigned.")

    assert len(first.issues) == 1
    assert len(second.issues) == 1

    assert first.is_valid is False
    assert second.is_valid is True

    assert first.warnings == []
    assert second.errors == []


def test_validate_valid_book_configuration(valid_book):
    result = ValidationResult()

    validate_book_configuration(valid_book, result)

    assert result.is_valid
    assert result.issues == []


def test_validate_incorrect_page_count(valid_book):
    valid_book.metadata.total_page_count = 10
    result = ValidationResult()

    validate_book_configuration(valid_book, result)

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.errors[0].message == (
        "Declared and calculated page counts do not match: declared 10, calculated 8."
    )


def test_validate_unsupported_printing(valid_book):
    valid_book.metadata.illustration_printing = "Unknown"
    result = ValidationResult()

    validate_book_configuration(valid_book, result)

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.errors[0].message == (
        "Unsupported illustration printing configuration: 'Unknown'."
    )


def test_validate_missing_copyright(valid_book):
    del valid_book.frontmatter["copyright"]
    result = ValidationResult()

    validate_book_configuration(valid_book, result)

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.errors[0].message == ("Missing copyright page content.")


@pytest.mark.parametrize(
    ("attribute", "value", "expected_message"),
    [
        (
            "bleed",
            True,
            "Bleed interiors are not currently supported.",
        ),
        (
            "page_numbers",
            True,
            "Page numbers are not currently supported.",
        ),
        (
            "illustration_placement",
            "Above Story Text",
            "Unsupported illustration placement: 'Above Story Text'.",
        ),
    ],
)
def test_validate_unsupported_layout_settings(
    valid_book,
    attribute,
    value,
    expected_message,
):
    setattr(valid_book.metadata, attribute, value)

    result = ValidationResult()

    validate_book_configuration(valid_book, result)

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.errors[0].message == expected_message


@pytest.mark.parametrize(
    "placement",
    [
        "below story text",
        "BELOW STORY TEXT",
        "  Below Story Text  ",
    ],
)
def test_validate_normalizes_illustration_placement(
    valid_book,
    placement,
):
    valid_book.metadata.illustration_placement = placement
    result = ValidationResult()

    validate_book_configuration(valid_book, result)

    assert result.is_valid
    assert result.issues == []


def test_validate_missing_isbn(valid_book):
    valid_book.metadata.isbn = None
    result = ValidationResult()

    validate_book_configuration(valid_book, result)

    assert result.is_valid
    assert result.errors == []
    assert len(result.warnings) == 1
    assert result.warnings[0].message == ("ISBN not yet assigned.")


def test_validate_existing_book_assets(
    book_with_assets,
    book_dir,
):
    result = ValidationResult()

    validate_book_assets(
        book_with_assets,
        book_dir,
        result,
    )

    assert result.is_valid
    assert result.issues == []


@pytest.mark.parametrize(
    ("directory", "illustration_format"),
    [
        ("illustrations_vector", IllustrationFormat.SVG),
        ("artwork/story", IllustrationFormat.PNG),
        ("illustrations", IllustrationFormat.SVG),
    ],
)
def test_validate_configured_story_illustrations(
    book_with_assets,
    book_dir,
    directory,
    illustration_format,
):
    book = book_with_assets

    book.metadata.illustration_directory = directory
    book.metadata.illustration_format = illustration_format

    illustration_dir = book_dir / directory
    illustration_dir.mkdir(parents=True, exist_ok=True)

    for story_page in book.manuscript.pages:
        filename = f"Image{story_page.page_number:02d}.{illustration_format.value}"

        (illustration_dir / filename).touch()

    result = ValidationResult()

    validate_book_assets(
        book,
        book_dir,
        result,
    )

    assert result.is_valid
    assert result.issues == []


def test_validate_missing_story_illustrations(
    book_with_assets,
    book_dir,
):
    first = book_dir / "illustrations" / "Image01.png"
    third = book_dir / "illustrations" / "Image03.png"

    first.unlink()
    third.unlink()

    result = ValidationResult()

    validate_book_assets(
        book_with_assets,
        book_dir,
        result,
    )

    assert not result.is_valid
    assert len(result.errors) == 2

    assert [issue.message for issue in result.errors] == [
        f"Missing story illustration: {first}",
        f"Missing story illustration: {third}",
    ]


def test_validate_missing_svg_story_illustration(
    book_with_assets,
    book_dir,
):
    book = book_with_assets

    book.metadata.illustration_directory = "illustrations_vector"
    book.metadata.illustration_format = IllustrationFormat.SVG

    illustration_dir = book_dir / "illustrations_vector"
    illustration_dir.mkdir()

    (illustration_dir / "Image01.svg").touch()
    (illustration_dir / "Image03.svg").touch()

    missing_path = illustration_dir / "Image02.svg"

    result = ValidationResult()

    validate_book_assets(
        book,
        book_dir,
        result,
    )

    assert not result.is_valid
    assert len(result.errors) == 1

    assert result.errors[0].message == (f"Missing story illustration: {missing_path}")


def test_validate_missing_title_illustration(
    book_with_assets,
    book_dir,
):
    book_with_assets.metadata.title_illustration = "MissingTitle.png"

    expected_path = book_dir / "frontmatter" / "MissingTitle.png"

    result = ValidationResult()

    validate_book_assets(
        book_with_assets,
        book_dir,
        result,
    )

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.errors[0].message == (f"Missing title illustration: {expected_path}")


def test_validate_without_title_illustration(
    book_with_assets,
    book_dir,
):
    book_with_assets.metadata.title_illustration = None
    result = ValidationResult()

    validate_book_assets(
        book_with_assets,
        book_dir,
        result,
    )

    assert result.is_valid
    assert result.issues == []


def test_validate_existing_meet_the_cats_photo(
    book_with_assets,
    book_dir,
    supporting_content,
):
    book_with_assets.backmatter["MeetTheCats"] = supporting_content

    book_with_assets.metadata.meet_the_cats_photo = "MeetTheCats.png"

    (book_dir / "backmatter" / "MeetTheCats.png").touch()

    result = ValidationResult()

    validate_book_assets(
        book_with_assets,
        book_dir,
        result,
    )

    assert result.is_valid
    assert result.issues == []


def test_validate_missing_meet_the_cats_photo(
    book_with_assets,
    book_dir,
    supporting_content,
):
    book_with_assets.backmatter["MeetTheCats"] = supporting_content

    book_with_assets.metadata.meet_the_cats_photo = "MissingPhoto.png"

    expected_path = book_dir / "backmatter" / "MissingPhoto.png"

    result = ValidationResult()

    validate_book_assets(
        book_with_assets,
        book_dir,
        result,
    )

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.errors[0].message == (
        f"Missing Meet the Cats photograph: {expected_path}"
    )


def test_validate_without_meet_the_cats_photo(
    book_with_assets,
    book_dir,
    supporting_content,
):
    book_with_assets.backmatter["MeetTheCats"] = supporting_content

    book_with_assets.metadata.meet_the_cats_photo = None
    result = ValidationResult()

    validate_book_assets(
        book_with_assets,
        book_dir,
        result,
    )

    assert result.is_valid
    assert result.issues == []


def test_validate_photo_without_meet_the_cats_page(
    book_with_assets,
    book_dir,
):
    book_with_assets.metadata.meet_the_cats_photo = "MissingPhoto.png"

    result = ValidationResult()

    validate_book_assets(
        book_with_assets,
        book_dir,
        result,
    )

    assert result.is_valid
    assert result.issues == []


def test_validate_existing_font_files(
    valid_book,
    fonts_dir,
):
    result = ValidationResult()

    validate_font_files(
        valid_book,
        fonts_dir,
        result,
    )

    assert result.is_valid
    assert result.issues == []


def test_validate_missing_font_files(
    valid_book,
    fonts_dir,
):
    font_family = valid_book.metadata.interior_font
    family_dir = fonts_dir / font_family

    bold = family_dir / f"{font_family}-Bold.ttf"
    italic = family_dir / f"{font_family}-Italic.ttf"

    bold.unlink()
    italic.unlink()

    result = ValidationResult()

    validate_font_files(
        valid_book,
        fonts_dir,
        result,
    )

    assert not result.is_valid
    assert len(result.errors) == 2

    assert [issue.message for issue in result.errors] == [
        f"Missing font file: {bold}",
        f"Missing font file: {italic}",
    ]


def test_validate_missing_font_family(
    valid_book,
    fonts_dir,
):
    valid_book.metadata.interior_font = "UnknownFont"
    result = ValidationResult()

    validate_font_files(
        valid_book,
        fonts_dir,
        result,
    )

    assert not result.is_valid
    assert len(result.errors) == len(FONT_VARIANTS)

    for variant in FONT_VARIANTS:
        expected_path = fonts_dir / "UnknownFont" / f"UnknownFont-{variant}.ttf"

        assert f"Missing font file: {expected_path}" in [
            issue.message for issue in result.errors
        ]


def test_validate_book_success(
    book_with_assets,
    book_dir,
    fonts_dir,
):
    result = validate_book(
        book_with_assets,
        book_dir,
        fonts_dir,
    )

    assert isinstance(result, ValidationResult)
    assert result.is_valid
    assert result.issues == []


def test_validate_book_with_warnings(
    book_with_assets,
    book_dir,
    fonts_dir,
):
    book_with_assets.metadata.isbn = None

    result = validate_book(
        book_with_assets,
        book_dir,
        fonts_dir,
    )

    assert result.is_valid
    assert result.errors == []
    assert len(result.warnings) == 1
    assert result.warnings[0].message == ("ISBN not yet assigned.")


def test_validate_book_collects_multiple_issues(
    book_with_assets,
    book_dir,
    fonts_dir,
):
    metadata = book_with_assets.metadata

    metadata.total_page_count = 10
    metadata.page_numbers = True
    metadata.isbn = None

    illustration = book_dir / "illustrations" / "Image02.png"
    illustration.unlink()

    font = fonts_dir / metadata.interior_font / f"{metadata.interior_font}-Bold.ttf"
    font.unlink()

    result = validate_book(
        book_with_assets,
        book_dir,
        fonts_dir,
    )

    assert not result.is_valid
    assert len(result.errors) == 4
    assert len(result.warnings) == 1
    assert len(result.issues) == 5

    assert [issue.message for issue in result.errors] == [
        "Declared and calculated page counts do not match: declared 10, calculated 8.",
        "Page numbers are not currently supported.",
        f"Missing story illustration: {illustration}",
        f"Missing font file: {font}",
    ]

    assert result.warnings[0].message == ("ISBN not yet assigned.")


def test_book_validation_error():
    result = ValidationResult()

    result.add_error("Missing illustration.")
    result.add_error("Missing font.")
    result.add_warning("ISBN not yet assigned.")

    error = BookValidationError(result)

    assert error.result is result

    assert str(error) == ("Book validation failed: 2 error(s), 1 warning(s).")


def test_book_validation_error_is_value_error():
    result = ValidationResult()
    result.add_error("Invalid book configuration.")

    error = BookValidationError(result)

    assert isinstance(error, ValueError)
