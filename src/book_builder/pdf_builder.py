from pathlib import Path

from reportlab.pdfgen.canvas import Canvas

from book_builder.book import load_book
from book_builder.geometry import PageGeometry
from book_builder.page_layouts import (
    draw_copyright_page,
    draw_title_page,
)
from book_builder.typography import register_fonts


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
) -> Path:
    """Generate the book's interior PDF."""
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

    copyright_content = book.frontmatter.get("copyright")

    if copyright_content is None:
        raise ValueError("Missing copyright page content.")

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

    # Page 1: Title page
    draw_title_page(
        canvas,
        metadata,
        geometry,
        illustration_path,
    )

    canvas.showPage()

    # Page 2: Copyright page
    draw_copyright_page(
        canvas,
        metadata,
        geometry,
        copyright_content,
    )

    canvas.showPage()

    canvas.save()

    return output_path
