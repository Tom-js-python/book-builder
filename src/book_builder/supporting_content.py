import re
from pathlib import Path
from string import Template

from book_builder.models import BookMetadata, SupportingContent


def substitute_metadata(
    text: str,
    metadata: BookMetadata,
) -> str:
    """Replace supported metadata placeholders in a text document."""
    values = {
        "main_title": metadata.main_title,
        "subtitle": metadata.subtitle or "",
        "series_title": metadata.series_title or "",
        "author": metadata.author,
        "publication_year": str(metadata.publication_year),
        "edition": metadata.edition,
        "isbn": metadata.isbn or "TBD",
    }

    try:
        return Template(text).substitute(values)
    except KeyError as exc:
        raise ValueError(f"Unknown metadata placeholder: {exc.args[0]}") from exc


def parse_supporting_content(text: str) -> SupportingContent:
    """Parse a heading followed by plain-text paragraphs."""
    text = text.strip()

    if not text:
        raise ValueError("Supporting content is empty.")

    lines = text.splitlines()
    heading_line = lines[0].strip()

    if not heading_line.startswith("# "):
        raise ValueError("Supporting content must begin with a '# ' heading.")

    heading = heading_line[2:].strip()

    body = "\n".join(lines[1:]).strip()

    paragraphs = [
        " ".join(paragraph.split())
        for paragraph in re.split(r"\n\s*\n", body)
        if paragraph.strip()
    ]

    return SupportingContent(
        heading=heading,
        paragraphs=paragraphs,
    )


def load_supporting_content(
    path: Path,
    metadata: BookMetadata,
) -> SupportingContent:
    """Read, resolve and parse a supporting content file."""
    text = path.read_text(encoding="utf-8-sig")
    resolved_text = substitute_metadata(text, metadata)

    return parse_supporting_content(resolved_text)


def load_supporting_directory(
    directory: Path,
    metadata: BookMetadata,
) -> dict[str, SupportingContent]:
    """Load supporting text documents from a directory."""
    if not directory.exists():
        return {}

    if not directory.is_dir():
        raise NotADirectoryError(directory)

    return {
        path.stem: load_supporting_content(path, metadata)
        for path in sorted(directory.glob("*.txt"))
        if path.is_file()
    }
