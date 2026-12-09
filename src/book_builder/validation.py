from book_builder.models import Book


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
