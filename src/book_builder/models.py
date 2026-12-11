from enum import StrEnum
from pathlib import Path
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class IllustrationFormat(StrEnum):
    """Supported file formats for story illustrations."""

    PNG = "png"
    SVG = "svg"


class TrimSize(BaseModel):
    """Physical dimensions of a book, measured in inches."""

    width: float = Field(gt=0)
    height: float = Field(gt=0)


class AgeRange(BaseModel):
    """Intended age range of the book's readers."""

    minimum: int = Field(ge=0)
    maximum: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_age_range(self) -> Self:
        if self.maximum < self.minimum:
            raise ValueError("Maximum age must not be less than minimum age.")
        return self


class BookMetadata(BaseModel):
    """Validated bibliographic and production metadata for a book."""

    model_config = ConfigDict(extra="forbid")

    # Bibliographic information
    series_title: str | None = None
    series_number: int | None = Field(default=None, gt=0)
    main_title: str = Field(min_length=1)
    title_page_title: str | None = None
    subtitle: str | None = None
    author: str = Field(min_length=1)
    publication_year: int = Field(gt=0)
    edition: str
    isbn: str | None = None

    # Audience and language
    language: str
    spelling_convention: str
    target_age: AgeRange

    # Printing specifications
    format: str
    trim_size: TrimSize
    interior_ink: str
    paper: str
    cover_finish: str
    bleed: bool

    # Page configuration
    total_page_count: int = Field(gt=0)
    story_page_count: int = Field(gt=0)
    interior_font: str
    story_font_size: float = Field(gt=0)
    margins: float = Field(ge=0)
    page_numbers: bool
    illustration_placement: str
    illustration_printing: str
    illustration_directory: str = Field(
        default="illustrations",
        min_length=1,
    )
    illustration_format: IllustrationFormat = IllustrationFormat.PNG

    # Supporting artwork
    title_illustration: str | None = None
    meet_the_cats_photo: str | None = None
    photo_brightness: float = Field(default=1.0, gt=0)
    photo_contrast: float = Field(default=1.0, gt=0)
    photo_caption: str | None = None

    # AI disclosure
    ai_generated_text: bool
    ai_generated_illustrations: bool

    @field_validator("illustration_directory")
    @classmethod
    def validate_illustration_directory(cls, value: str) -> str:
        """Ensure the illustration directory is relative to the book."""
        value = value.strip()

        if not value:
            raise ValueError("Illustration directory must not be empty.")

        path = Path(value)

        if path.is_absolute() or ".." in path.parts:
            raise ValueError(
                "Illustration directory must be relative to the book directory."
            )

        return value

    @model_validator(mode="after")
    def validate_page_configuration(self) -> Self:
        if self.story_page_count > self.total_page_count:
            raise ValueError("Story page count cannot exceed total page count.")

        if self.margins * 2 >= min(
            self.trim_size.width,
            self.trim_size.height,
        ):
            raise ValueError("Margins leave insufficient space for page content.")

        return self

    @model_validator(mode="after")
    def validate_title_page_title(self) -> Self:
        """Ensure the display title matches the official title."""
        if self.title_page_title is not None:
            normalized_title = " ".join(self.display_title.split())
            normalized_main_title = " ".join(self.main_title.split())

            if normalized_title != normalized_main_title:
                raise ValueError("Title page title must match the main title.")

        return self

    @property
    def display_title(self) -> str:
        """Return the title formatted for the title page."""
        if self.title_page_title is not None:
            return self.title_page_title.replace("\\n", "\n")

        return self.main_title


class StoryPage(BaseModel):
    """A single illustrated page of a story."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    page_number: int = Field(gt=0)
    story_text: str = Field(min_length=1)
    illustration_description: str = Field(min_length=1)

    @property
    def display_text(self) -> str:
        """Return story text with intentional line breaks."""
        return self.story_text.replace("\\n", "\n")


class Manuscript(BaseModel):
    """A complete manuscript containing ordered story pages."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    title: str = Field(min_length=1)
    pages: list[StoryPage] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_page_sequence(self) -> Self:
        for expected, page in enumerate(self.pages, start=1):
            if page.page_number != expected:
                raise ValueError(
                    f"Expected page {expected}, but found page {page.page_number}."
                )

        return self

    @property
    def page_count(self) -> int:
        """Return the number of story pages."""
        return len(self.pages)


class SupportingContent(BaseModel):
    """A supporting document containing a heading and paragraphs."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    heading: str = Field(min_length=1)
    paragraphs: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_paragraphs(self) -> Self:
        if any(not paragraph.strip() for paragraph in self.paragraphs):
            raise ValueError("Paragraphs must not be empty.")

        return self


class Book(BaseModel):
    """A book containing validated metadata and manuscript data."""

    model_config = ConfigDict(extra="forbid")

    metadata: BookMetadata
    manuscript: Manuscript
    frontmatter: dict[str, SupportingContent] = Field(default_factory=dict)
    backmatter: dict[str, SupportingContent] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_consistency(self) -> Self:
        if self.metadata.main_title != self.manuscript.title:
            raise ValueError(
                "Metadata and manuscript titles do not match: "
                f"{self.metadata.main_title!r} and "
                f"{self.manuscript.title!r}."
            )

        if self.metadata.story_page_count != self.manuscript.page_count:
            raise ValueError(
                "Metadata and manuscript story page counts do not match: "
                f"{self.metadata.story_page_count} and "
                f"{self.manuscript.page_count}."
            )

        return self
