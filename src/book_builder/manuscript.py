from enum import Enum, auto
from pathlib import Path

from book_builder.models import Manuscript, StoryPage


class ParserState(Enum):
    """Current position within the manuscript structure."""

    TITLE = auto()
    PAGE = auto()
    STORY_TEXT = auto()
    ILLUSTRATION = auto()


def parse_manuscript(text: str) -> Manuscript:
    """Parse manuscript text into a validated Manuscript object."""
    state = ParserState.TITLE

    title = ""
    pages: list[StoryPage] = []

    page_number: int | None = None
    story_lines: list[str] = []
    illustration_lines: list[str] = []

    def finish_page() -> None:
        """Validate and append the current story page."""
        if page_number is None:
            return

        pages.append(
            StoryPage(
                page_number=page_number,
                story_text=" ".join(story_lines),
                illustration_description=" ".join(illustration_lines),
            )
        )

    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()

        if not line:
            continue

        if state == ParserState.TITLE:
            title = line
            state = ParserState.PAGE
            continue

        if line.startswith("Page:"):
            finish_page()

            value = line.split(":", maxsplit=1)[1].strip()

            try:
                page_number = int(value)
            except ValueError as exc:
                raise ValueError(
                    f"Invalid page number on line {line_number}: {value}"
                ) from exc

            story_lines = []
            illustration_lines = []
            state = ParserState.PAGE
            continue

        if line.startswith("Story text:"):
            if page_number is None or state != ParserState.PAGE:
                raise ValueError(f"Unexpected story text on line {line_number}.")

            value = line.split(":", maxsplit=1)[1].strip()
            story_lines.append(value)
            state = ParserState.STORY_TEXT
            continue

        if line.startswith("Illustration:"):
            if state != ParserState.STORY_TEXT:
                raise ValueError(f"Unexpected illustration on line {line_number}.")

            value = line.split(":", maxsplit=1)[1].strip()
            illustration_lines.append(value)
            state = ParserState.ILLUSTRATION
            continue

        if state == ParserState.STORY_TEXT:
            story_lines.append(line)
        elif state == ParserState.ILLUSTRATION:
            illustration_lines.append(line)
        else:
            raise ValueError(f"Unexpected content on line {line_number}: {line}")

    finish_page()

    return Manuscript(title=title, pages=pages)


def load_manuscript(path: Path) -> Manuscript:
    """Read, parse and validate a manuscript file."""
    text = path.read_text(encoding="utf-8-sig")
    return parse_manuscript(text)
