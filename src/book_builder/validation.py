from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from book_builder.illustration_paths import get_story_illustration_path
from book_builder.models import Book
from book_builder.typography import FONT_VARIANTS


class ValidationSeverity(StrEnum):
    """Severity of a validation issue."""

    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True)
class ValidationIssue:
    """An individual validation error or warning."""

    severity: ValidationSeverity
    message: str


@dataclass
class ValidationResult:
    """A collection of validation errors and warnings."""

    issues: list[ValidationIssue] = field(default_factory=list)

    def add_error(self, message: str) -> None:
        """Record a validation error."""
        self.issues.append(
            ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message=message,
            )
        )

    def add_warning(self, message: str) -> None:
        """Record a validation warning."""
        self.issues.append(
            ValidationIssue(
                severity=ValidationSeverity.WARNING,
                message=message,
            )
        )

    @property
    def errors(self) -> list[ValidationIssue]:
        """Return all validation errors."""
        return [
            issue for issue in self.issues if issue.severity == ValidationSeverity.ERROR
        ]

    @property
    def warnings(self) -> list[ValidationIssue]:
        """Return all validation warnings."""
        return [
            issue
            for issue in self.issues
            if issue.severity == ValidationSeverity.WARNING
        ]

    @property
    def is_valid(self) -> bool:
        """Return whether validation passed without errors."""
        return not self.errors


class BookValidationError(ValueError):
    """Raised when a book fails pre-generation validation."""

    def __init__(self, result: ValidationResult) -> None:
        self.result = result

        error_count = len(result.errors)
        warning_count = len(result.warnings)

        super().__init__(
            "Book validation failed: "
            f"{error_count} error(s), "
            f"{warning_count} warning(s)."
        )


def calculate_expected_page_count(book: Book) -> int:
    """Calculate the interior page count from the book configuration."""
    printing = book.metadata.illustration_printing.strip().lower()

    if printing not in {"single-sided", "double-sided"}:
        raise ValueError(
            "Unsupported illustration printing configuration: "
            f"{book.metadata.illustration_printing!r}."
        )

    # Title and copyright pages.
    frontmatter_pages = 2

    # Illustrated story pages.
    story_pages = book.manuscript.page_count

    # Optional back matter pages.
    backmatter_pages = sum(
        name in book.backmatter
        for name in (
            "MeetTheCats",
            "DrawYourOwnAdventure",
        )
    )

    illustrated_pages = story_pages + backmatter_pages

    if printing == "single-sided":
        illustrated_pages *= 2

    return frontmatter_pages + illustrated_pages


def validate_book_configuration(
    book: Book,
    result: ValidationResult,
) -> None:
    """Validate the book's configuration and supporting content."""
    metadata = book.metadata

    try:
        expected_page_count = calculate_expected_page_count(book)
    except ValueError as exc:
        result.add_error(str(exc))
    else:
        if metadata.total_page_count != expected_page_count:
            result.add_error(
                "Declared and calculated page counts do not match: "
                f"declared {metadata.total_page_count}, "
                f"calculated {expected_page_count}."
            )

    if "copyright" not in book.frontmatter:
        result.add_error("Missing copyright page content.")

    if metadata.bleed:
        result.add_error("Bleed interiors are not currently supported.")

    if metadata.page_numbers:
        result.add_error("Page numbers are not currently supported.")

    if metadata.illustration_placement.strip().lower() != "below story text":
        result.add_error(
            f"Unsupported illustration placement: {metadata.illustration_placement!r}."
        )

    if metadata.isbn is None:
        result.add_warning("ISBN not yet assigned.")


def validate_book_assets(
    book: Book,
    book_dir: Path,
    result: ValidationResult,
) -> None:
    """Validate the existence of required book assets."""
    metadata = book.metadata

    for story_page in book.manuscript.pages:
        illustration_path = get_story_illustration_path(
            book_dir=book_dir,
            metadata=metadata,
            page_number=story_page.page_number,
        )

        if not illustration_path.is_file():
            result.add_error(f"Missing story illustration: {illustration_path}")

    if metadata.title_illustration:
        illustration_path = book_dir / "frontmatter" / metadata.title_illustration

        if not illustration_path.is_file():
            result.add_error(f"Missing title illustration: {illustration_path}")

    if "MeetTheCats" in book.backmatter and metadata.meet_the_cats_photo:
        photo_path = book_dir / "backmatter" / metadata.meet_the_cats_photo

        if not photo_path.is_file():
            result.add_error(f"Missing Meet the Cats photograph: {photo_path}")


def validate_font_files(
    book: Book,
    fonts_dir: Path,
    result: ValidationResult,
) -> None:
    """Validate the existence of required interior font files."""
    font_family = book.metadata.interior_font
    family_dir = fonts_dir / font_family

    for variant in FONT_VARIANTS:
        font_name = f"{font_family}-{variant}"
        font_path = family_dir / f"{font_name}.ttf"

        if not font_path.is_file():
            result.add_error(f"Missing font file: {font_path}")


def validate_book(
    book: Book,
    book_dir: Path,
    fonts_dir: Path,
) -> ValidationResult:
    """Validate a book before generating its interior PDF."""
    result = ValidationResult()

    validate_book_configuration(book, result)
    validate_book_assets(book, book_dir, result)
    validate_font_files(book, fonts_dir, result)

    return result
