from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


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

    # Supporting artwork
    title_illustration: str | None = None
    meet_the_cats_photo: str | None = None
    photo_caption: str | None = None

    # AI disclosure
    ai_generated_text: bool
    ai_generated_illustrations: bool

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
