import argparse
from collections.abc import Sequence
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path


@dataclass(frozen=True)
class BuildPaths:
    """Resolved filesystem paths for a book build."""

    book_dir: Path
    fonts_dir: Path
    output_path: Path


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


def main(argv: Sequence[str] | None = None) -> None:
    """Run the Book Builder command-line application."""
    parser = create_parser()
    args = parser.parse_args(argv)

    paths = resolve_paths(
        book_dir=args.book_dir,
        fonts_dir=args.fonts_dir,
        output_path=args.output,
    )

    print("BOOK BUILDER")
    print()
    print(f"Book directory:  {paths.book_dir}")
    print(f"Fonts directory: {paths.fonts_dir}")
    print(f"Output PDF:      {paths.output_path}")
