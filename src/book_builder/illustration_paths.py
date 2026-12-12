from pathlib import Path

from book_builder.models import BookMetadata


def get_story_illustration_path(
    book_dir: Path,
    metadata: BookMetadata,
    page_number: int,
) -> Path:
    """Construct the configured illustration path for a story page."""
    if page_number <= 0:
        raise ValueError("Story page number must be positive.")

    filename = f"Image{page_number:02d}.{metadata.illustration_format.value}"

    return book_dir / metadata.illustration_directory / filename
