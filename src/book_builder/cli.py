import argparse
from collections.abc import Sequence
from dataclasses import dataclass
from enum import IntEnum
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

from book_builder.book import load_book
from book_builder.image_processing import ArtworkDiagnostic
from book_builder.output import publish_pdf, temporary_pdf_path
from book_builder.pdf_builder import render_interior
from book_builder.pdf_validation import validate_generated_pdf
from book_builder.terminal import Terminal
from book_builder.validation import validate_book


@dataclass(frozen=True)
class BuildPaths:
    """Resolved filesystem paths for a book build."""

    book_dir: Path
    fonts_dir: Path
    output_path: Path


class ExitCode(IntEnum):
    """Standard command-line application exit codes."""

    SUCCESS = 0
    FAILURE = 1
    USAGE_ERROR = 2
    INTERRUPTED = 130


def create_parser() -> argparse.ArgumentParser:
    """Create the command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="book-builder",
        description=(
            "Generate print-ready illustrated storybooks and colouring books."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  book-builder ../Books/MyBook\n"
            "  book-builder ../Books/MyBook --fonts-dir ../fonts\n"
            "  book-builder ../Books/MyBook --output interior.pdf"
        ),
    )

    parser.add_argument(
        "book_dir",
        type=Path,
        help="Path to the book's project directory.",
    )

    parser.add_argument(
        "--fonts-dir",
        type=Path,
        help=(
            "Path to the shared fonts directory. "
            "Defaults to the fonts directory two levels "
            "above the book directory."
        ),
    )

    parser.add_argument(
        "--output",
        type=Path,
        help=(
            "Path to the generated interior PDF. "
            "Defaults to output/interior.pdf "
            "inside the book directory."
        ),
    )

    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow replacement of an existing output PDF.",
    )

    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable ANSI colour output.",
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {version('book-builder')}",
    )

    return parser


def resolve_paths(
    book_dir: Path,
    fonts_dir: Path | None = None,
    output_path: Path | None = None,
) -> BuildPaths:
    """Resolve explicit and default paths for a book build."""
    book_dir = book_dir.expanduser().resolve()

    if fonts_dir is None:
        fonts_dir = book_dir.parent.parent / "fonts"
    else:
        fonts_dir = fonts_dir.expanduser().resolve()

    if output_path is None:
        output_path = book_dir / "output" / "interior.pdf"
    else:
        output_path = output_path.expanduser().resolve()

    return BuildPaths(
        book_dir=book_dir,
        fonts_dir=fonts_dir,
        output_path=output_path,
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run the Book Builder command-line application."""
    parser = create_parser()
    args = parser.parse_args(argv)

    terminal = Terminal(no_color=args.no_color)

    try:
        return run_build(args, terminal)
    except KeyboardInterrupt:
        terminal.finish_progress()
        terminal.warning("Build interrupted by user.")
        return ExitCode.INTERRUPTED


def run_build(
    args: argparse.Namespace,
    terminal: Terminal,
) -> ExitCode:
    """Execute the book build workflow."""
    try:
        paths = resolve_paths(
            book_dir=args.book_dir,
            fonts_dir=args.fonts_dir,
            output_path=args.output,
        )
    except (OSError, RuntimeError, ValueError) as exc:
        terminal.error(f"Unable to resolve build paths: {exc}")
        return ExitCode.FAILURE

    terminal.application_header(version("book-builder"))

    terminal.write(f"Book directory:  {paths.book_dir}")
    terminal.write(f"Fonts directory: {paths.fonts_dir}")
    terminal.write(f"Output PDF:      {paths.output_path}")
    terminal.write()

    try:
        book = load_book(paths.book_dir)
    except (OSError, ValueError) as exc:
        terminal.error(f"Unable to load book: {exc}")
        return ExitCode.FAILURE

    terminal.book_summary(book.metadata)

    terminal.section(
        1,
        4,
        "Validating book",
    )

    try:
        pre_validation = validate_book(
            book=book,
            book_dir=paths.book_dir,
            fonts_dir=paths.fonts_dir,
        )
    except (OSError, ValueError) as exc:
        terminal.error(f"Unable to validate book: {exc}")
        return ExitCode.FAILURE

    terminal.validation_report(
        pre_validation,
        success_message="Pre-generation validation passed.",
        failure_message="Pre-generation validation failed.",
    )

    terminal.separator()

    if not pre_validation.is_valid:
        return ExitCode.FAILURE

    if paths.output_path.suffix.lower() != ".pdf":
        terminal.error("Output filename must have a .pdf extension.")
        return ExitCode.FAILURE

    if paths.output_path.exists() and not args.overwrite:
        terminal.error(f"Output PDF already exists: {paths.output_path}")
        terminal.write("Use --overwrite to replace the existing PDF.")
        return ExitCode.FAILURE

    terminal.section(
        2,
        4,
        "Generating interior",
    )

    artwork_diagnostics: list[ArtworkDiagnostic] = []
    total_pages = book.metadata.total_page_count

    try:
        with temporary_pdf_path(paths.output_path) as temporary_path:
            start_time = perf_counter()

            try:
                terminal.start_progress(total_pages)

                generated_path = render_interior(
                    book=book,
                    book_dir=paths.book_dir,
                    fonts_dir=paths.fonts_dir,
                    output_path=temporary_path,
                    on_page_complete=lambda completed: terminal.update_progress(
                        completed,
                        total_pages,
                    ),
                    on_image_placed=artwork_diagnostics.append,
                )

                elapsed_seconds = perf_counter() - start_time
                file_size = generated_path.stat().st_size

            except (OSError, ValueError) as exc:
                terminal.finish_progress()
                terminal.error(f"Unable to generate interior PDF: {exc}")
                return ExitCode.FAILURE

            finally:
                terminal.finish_progress()

            terminal.generation_summary(
                output_path=generated_path,
                file_size=file_size,
                elapsed_seconds=elapsed_seconds,
            )

            terminal.separator()

            terminal.section(
                3,
                4,
                "Artwork quality report",
            )

            terminal.artwork_report(artwork_diagnostics)

            terminal.separator()

            terminal.section(
                4,
                4,
                "Validating generated PDF",
            )

            try:
                post_validation = validate_generated_pdf(
                    pdf_path=generated_path,
                    book=book,
                    artwork_diagnostics=artwork_diagnostics,
                )
            except (OSError, ValueError) as exc:
                terminal.error(f"Unable to validate generated PDF: {exc}")
                return ExitCode.FAILURE

            terminal.validation_report(
                post_validation,
                success_message="Post-generation validation passed.",
                failure_message="Post-generation validation failed.",
            )

            terminal.separator()

            if post_validation.is_valid:
                publish_pdf(
                    temporary_path=generated_path,
                    output_path=paths.output_path,
                    overwrite=args.overwrite,
                )

                terminal.success("Validated interior PDF published.")

            terminal.build_summary(
                output_path=paths.output_path,
                total_pages=total_pages,
                artwork_count=len(artwork_diagnostics),
                file_size=file_size,
                elapsed_seconds=elapsed_seconds,
                pre_validation=pre_validation,
                post_validation=post_validation,
            )

            terminal.separator()

            return ExitCode.SUCCESS if post_validation.is_valid else ExitCode.FAILURE

    except OSError as exc:
        terminal.error(f"Unable to complete PDF build: {exc}")
        return ExitCode.FAILURE
