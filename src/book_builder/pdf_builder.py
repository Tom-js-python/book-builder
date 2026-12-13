from collections.abc import Callable
from pathlib import Path

from reportlab.pdfgen.canvas import Canvas

from book_builder.artwork_diagnostics import create_artwork_diagnostic
from book_builder.book import load_book
from book_builder.geometry import PageGeometry
from book_builder.illustration_paths import get_story_illustration_path
from book_builder.image_processing import (
    ArtworkDiagnostic,
    ImagePlacement,
)
from book_builder.models import Book
from book_builder.page_layouts import (
    draw_activity_page,
    draw_copyright_page,
    draw_meet_the_cats_page,
    draw_story_page,
    draw_title_page,
)
from book_builder.typography import register_fonts
from book_builder.validation import (
    BookValidationError,
    validate_book,
)


def build_title_page(
    book_dir: Path,
    fonts_dir: Path,
    output_path: Path,
) -> Path:
    """Generate a standalone title page PDF."""
    book = load_book(book_dir)
    metadata = book.metadata

    geometry = PageGeometry.from_metadata(metadata)

    register_fonts(
        fonts_dir,
        metadata.interior_font,
    )

    illustration_path = None

    if metadata.title_illustration:
        illustration_path = book_dir / "frontmatter" / metadata.title_illustration

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    canvas = Canvas(
        str(output_path),
        pagesize=geometry.page_size,
    )

    canvas.setTitle(metadata.main_title)
    canvas.setAuthor(metadata.author)

    draw_title_page(
        canvas,
        metadata,
        geometry,
        illustration_path,
    )

    canvas.showPage()
    canvas.save()

    return output_path


def build_interior(
    book_dir: Path,
    fonts_dir: Path,
    output_path: Path,
    *,
    on_page_complete: Callable[[int], None] | None = None,
    on_image_placed: Callable[[ArtworkDiagnostic], None] | None = None,
) -> Path:
    """Generate the book's interior PDF."""
    book = load_book(book_dir)

    validation_result = validate_book(
        book=book,
        book_dir=book_dir,
        fonts_dir=fonts_dir,
    )

    if not validation_result.is_valid:
        raise BookValidationError(validation_result)

    return render_interior(
        book=book,
        book_dir=book_dir,
        fonts_dir=fonts_dir,
        output_path=output_path,
        on_page_complete=on_page_complete,
        on_image_placed=on_image_placed,
    )


def render_interior(
    book: Book,
    book_dir: Path,
    fonts_dir: Path,
    output_path: Path,
    *,
    on_page_complete: Callable[[int], None] | None = None,
    on_image_placed: Callable[[ArtworkDiagnostic], None] | None = None,
) -> Path:
    """Render an already loaded and validated book to PDF."""
    metadata = book.metadata

    single_sided = metadata.illustration_printing.strip().lower() == "single-sided"

    geometry = PageGeometry.from_metadata(metadata)

    register_fonts(
        fonts_dir,
        metadata.interior_font,
    )

    illustration_path = None

    if metadata.title_illustration:
        illustration_path = book_dir / "frontmatter" / metadata.title_illustration

    copyright_content = book.frontmatter.get("copyright")

    if copyright_content is None:
        raise ValueError("Missing copyright page content.")

    meet_the_cats_content = book.backmatter.get("MeetTheCats")

    meet_the_cats_photo_path = None

    if metadata.meet_the_cats_photo:
        meet_the_cats_photo_path = (
            book_dir / "backmatter" / metadata.meet_the_cats_photo
        )

    activity_content = book.backmatter.get("DrawYourOwnAdventure")

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    canvas = Canvas(
        str(output_path),
        pagesize=geometry.page_size,
    )

    canvas.setTitle(metadata.main_title)
    canvas.setAuthor(metadata.author)

    completed_pages = 0

    def finish_page() -> None:
        """Finish the current page and report progress."""
        nonlocal completed_pages

        canvas.showPage()
        completed_pages += 1

        if on_page_complete is not None:
            on_page_complete(completed_pages)

    def report_image(
        path: Path | None,
        placement: ImagePlacement | None,
    ) -> None:
        if on_image_placed is None:
            return

        if path is None or placement is None:
            return

        diagnostic = create_artwork_diagnostic(
            path=path,
            page_number=completed_pages + 1,
            placement=placement,
        )

        on_image_placed(diagnostic)

    # Page 1: Title page
    placement = draw_title_page(
        canvas,
        metadata,
        geometry,
        illustration_path,
    )

    report_image(illustration_path, placement)

    finish_page()

    # Page 2: Copyright page
    draw_copyright_page(
        canvas,
        metadata,
        geometry,
        copyright_content,
    )

    finish_page()

    # Illustrated story pages
    for story_page in book.manuscript.pages:
        illustration_path = get_story_illustration_path(
            book_dir=book_dir,
            metadata=metadata,
            page_number=story_page.page_number,
        )

        placement = draw_story_page(
            canvas,
            metadata,
            geometry,
            story_page,
            illustration_path,
        )

        report_image(illustration_path, placement)

        finish_page()

        # Blank reverse for single-sided illustrations
        if single_sided:
            finish_page()

    if meet_the_cats_content is not None:
        placement = draw_meet_the_cats_page(
            canvas,
            metadata,
            geometry,
            meet_the_cats_content,
            meet_the_cats_photo_path,
        )

        report_image(
            meet_the_cats_photo_path,
            placement,
        )

        finish_page()

        if single_sided:
            finish_page()

    if activity_content is not None:
        draw_activity_page(
            canvas,
            metadata,
            geometry,
            activity_content,
        )

        finish_page()

        if single_sided:
            finish_page()

    canvas.save()

    return output_path
