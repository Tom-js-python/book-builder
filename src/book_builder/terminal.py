import os
import sys
from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path
from statistics import mean
from typing import TextIO

from book_builder.image_processing import (
    ArtworkDiagnostic,
    ImageDiagnostic,
    SvgDiagnostic,
)
from book_builder.models import BookMetadata
from book_builder.pdf_validation import MINIMUM_RASTER_PPI
from book_builder.validation import (
    ValidationResult,
    ValidationSeverity,
)

PROGRESS_BAR_WIDTH = 30
PROGRESS_REPORT_INTERVAL = 25
BYTES_PER_MEBIBYTE = 1024**2


class AnsiStyle(StrEnum):
    """ANSI escape sequences for terminal text styling."""

    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    CYAN = "\033[36m"


class Terminal:
    """Present application information in a terminal."""

    def __init__(
        self,
        stream: TextIO | None = None,
        *,
        no_color: bool = False,
    ) -> None:
        self.stream = sys.stdout if stream is None else stream
        self.is_interactive = self.stream.isatty()

        self.use_color = (
            self.is_interactive
            and not no_color
            and not os.environ.get("NO_COLOR")
            and os.environ.get("TERM") != "dumb"
        )

        self.use_live_progress = (
            self.is_interactive and os.environ.get("TERM") != "dumb"
        )

        self._progress_active = False
        self._last_progress_bucket = -1

    def style(
        self,
        text: str,
        *styles: AnsiStyle,
    ) -> str:
        """Apply ANSI styles when colour output is enabled."""
        if not self.use_color or not styles:
            return text

        prefix = "".join(styles)

        return f"{prefix}{text}{AnsiStyle.RESET}"

    def write(self, text: str = "") -> None:
        """Write a line to the output stream."""
        print(text, file=self.stream)

    def separator(self) -> None:
        """Display a horizontal separator."""
        self.write(self.style("-" * 60, AnsiStyle.DIM))

    def section(
        self,
        number: int,
        total: int,
        heading: str,
    ) -> None:
        """Display a numbered section heading."""
        self.write()
        self.write(
            self.style(
                f"[{number}/{total}] {heading.upper()}",
                AnsiStyle.BOLD,
                AnsiStyle.CYAN,
            )
        )

    def application_header(self, version: str) -> None:
        """Display the application name and version."""
        self.write(
            self.style(
                "BOOK BUILDER",
                AnsiStyle.BOLD,
                AnsiStyle.CYAN,
            )
        )

        self.write(
            self.style(
                f"Version {version}",
                AnsiStyle.DIM,
            )
        )

        self.separator()

    def book_summary(self, metadata: BookMetadata) -> None:
        """Display bibliographic and production information."""
        self.write(
            self.style(
                metadata.main_title,
                AnsiStyle.BOLD,
            )
        )

        if metadata.subtitle:
            self.write(
                self.style(
                    metadata.subtitle,
                    AnsiStyle.DIM,
                )
            )

        self.write()

        trim_size = (
            f"{metadata.trim_size.width:g} x {metadata.trim_size.height:g} inches"
        )

        bleed = "Bleed" if metadata.bleed else "No bleed"

        illustrations = (
            f"{metadata.illustration_format.value.upper()} / "
            f"{metadata.illustration_printing.capitalize()}"
        )

        fields = (
            ("Author", metadata.author),
            ("Format", metadata.format),
            ("Trim size", trim_size),
            ("Interior", metadata.interior_ink),
            ("Bleed", bleed),
            ("Total pages", str(metadata.total_page_count)),
            ("Story pages", str(metadata.story_page_count)),
            ("Interior font", metadata.interior_font),
            ("Illustrations", illustrations),
        )

        for label, value in fields:
            padded_label = f"{label + ':':<16}"

            self.write(f"{self.style(padded_label, AnsiStyle.DIM)}{value}")

        self.separator()

    def success(self, message: str) -> None:
        """Display a successful operation."""
        self.write(
            self.style(
                f"[OK] {message}",
                AnsiStyle.GREEN,
            )
        )

    def warning(self, message: str) -> None:
        """Display a non-blocking warning."""
        self.write(
            self.style(
                f"[WARNING] {message}",
                AnsiStyle.YELLOW,
            )
        )

    def error(self, message: str) -> None:
        """Display an error."""
        self.write(
            self.style(
                f"[ERROR] {message}",
                AnsiStyle.RED,
            )
        )

    def validation_report(
        self,
        result: ValidationResult,
        *,
        success_message: str = "Validation passed.",
        failure_message: str = "Validation failed.",
    ) -> None:
        """Display validation issues and a summary."""
        for issue in result.issues:
            if issue.severity == ValidationSeverity.ERROR:
                self.error(issue.message)
            else:
                self.warning(issue.message)

        if result.is_valid:
            self.success(success_message)
        else:
            self.error(failure_message)

        self.write()

        error_count = len(result.errors)
        warning_count = len(result.warnings)

        error_style = AnsiStyle.RED if error_count else AnsiStyle.GREEN

        warning_style = AnsiStyle.YELLOW if warning_count else AnsiStyle.GREEN

        self.write(
            self.style(
                f"Errors: {error_count}",
                error_style,
            )
        )

        self.write(
            self.style(
                f"Warnings: {warning_count}",
                warning_style,
            )
        )

    def start_progress(self, total: int) -> None:
        """Start reporting progress for a new operation."""
        self._last_progress_bucket = -1
        self.update_progress(0, total)

    def update_progress(
        self,
        completed: int,
        total: int,
    ) -> None:
        """Report completed pages."""
        if total <= 0:
            raise ValueError("Progress total must be positive.")

        if not 0 <= completed <= total:
            raise ValueError("Completed pages must be between zero and total.")

        percentage = completed * 100 // total

        if self.use_live_progress:
            filled = completed * PROGRESS_BAR_WIDTH // total

            bar = "=" * filled + " " * (PROGRESS_BAR_WIDTH - filled)

            message = (
                f"[{bar}] {percentage:3d}%  {completed:>{len(str(total))}}/{total}"
            )

            styled_message = self.style(
                message,
                AnsiStyle.GREEN,
            )

            print(
                f"\r{styled_message}",
                end="",
                file=self.stream,
                flush=True,
            )

            self._progress_active = True

        else:
            bucket = percentage // PROGRESS_REPORT_INTERVAL

            if bucket > self._last_progress_bucket:
                self.write(f"Pages completed: {completed}/{total} ({percentage}%)")

                self._last_progress_bucket = bucket

        if completed == total:
            self.finish_progress()
            self.write("All pages generated. Saving PDF...")

    def finish_progress(self) -> None:
        """Finish the current live progress line."""
        if self._progress_active:
            print(
                file=self.stream,
                flush=True,
            )

            self._progress_active = False

    def generation_summary(
        self,
        output_path: Path,
        file_size: int,
        elapsed_seconds: float,
    ) -> None:
        """Display information about the generated PDF."""
        self.success("Temporary interior PDF saved.")
        self.write()

        file_size_mib = file_size / BYTES_PER_MEBIBYTE

        fields = (
            ("Temporary file", str(output_path)),
            ("File size", f"{file_size_mib:.2f} MiB"),
            ("Generation time", f"{elapsed_seconds:.2f} seconds"),
        )

        for label, value in fields:
            padded_label = f"{label + ':':<18}"

            self.write(f"{self.style(padded_label, AnsiStyle.DIM)}{value}")

    def _write_fields(
        self,
        fields: Sequence[tuple[str, str]],
        *,
        label_width: int = 28,
    ) -> None:
        """Display aligned labels and their corresponding values."""
        for label, value in fields:
            padded_label = f"{label + ':':<{label_width}}"

            self.write(f"{self.style(padded_label, AnsiStyle.DIM)}{value}")

    def artwork_report(
        self,
        diagnostics: Sequence[ArtworkDiagnostic],
    ) -> None:
        """Display artwork composition and print quality information."""
        svg_diagnostics = [
            diagnostic
            for diagnostic in diagnostics
            if isinstance(diagnostic, SvgDiagnostic)
        ]

        raster_diagnostics = [
            diagnostic
            for diagnostic in diagnostics
            if isinstance(diagnostic, ImageDiagnostic)
        ]

        total = len(diagnostics)
        svg_count = len(svg_diagnostics)
        raster_count = len(raster_diagnostics)
        unknown_count = total - svg_count - raster_count

        self._write_fields(
            (
                ("Total artwork placements", str(total)),
                ("SVG illustrations", str(svg_count)),
                ("Raster images", str(raster_count)),
            )
        )

        if unknown_count:
            self._write_fields((("Unclassified artwork", str(unknown_count)),))

        if not diagnostics:
            self.write()
            self.write("No artwork diagnostics recorded.")
            return

        self.write()

        if svg_diagnostics:
            self.write(f"SVG artwork: {svg_count / total:.1%}")

        if raster_diagnostics:
            self.write(f"Raster artwork: {raster_count / total:.1%}")

        self.write()

        if svg_diagnostics:
            self._svg_artwork_report(svg_diagnostics)

        if raster_diagnostics:
            self._raster_artwork_report(raster_diagnostics)

    def _svg_artwork_report(
        self,
        diagnostics: Sequence[SvgDiagnostic],
    ) -> None:
        """Display information about SVG source characteristics."""
        with_image_elements = [
            diagnostic
            for diagnostic in diagnostics
            if diagnostic.contains_image_elements
        ]

        if not with_image_elements:
            self.success(f"No image elements found in {len(diagnostics)} SVG sources.")
        else:
            self.warning(
                f"{len(with_image_elements)} of "
                f"{len(diagnostics)} SVG sources "
                "contain image elements."
            )

            for diagnostic in with_image_elements:
                self.write(f"  Page {diagnostic.page_number} - {diagnostic.path.name}")

        self.write()

    def _raster_artwork_report(
        self,
        diagnostics: Sequence[ImageDiagnostic],
    ) -> None:
        """Display effective print resolutions for raster artwork."""
        self.write(
            self.style(
                "Raster artwork inspection",
                AnsiStyle.BOLD,
            )
        )

        for diagnostic in diagnostics:
            self.write()

            self.write(
                self.style(
                    f"Page {diagnostic.page_number} - {diagnostic.path.name}",
                    AnsiStyle.BOLD,
                )
            )

            minimum_ppi = diagnostic.resolution.minimum_ppi

            self._write_fields(
                (
                    (
                        "Pixel dimensions",
                        f"{diagnostic.pixel_width} x {diagnostic.pixel_height}",
                    ),
                    (
                        "Printed dimensions",
                        f"{diagnostic.printed_width:.2f} x "
                        f"{diagnostic.printed_height:.2f} inches",
                    ),
                    (
                        "Effective resolution",
                        f"{minimum_ppi:.1f} PPI",
                    ),
                    (
                        "Recommended resolution",
                        f"{MINIMUM_RASTER_PPI:.0f} PPI",
                    ),
                )
            )

            if minimum_ppi >= MINIMUM_RASTER_PPI:
                self.success("Meets recommended resolution.")
            else:
                self.warning("Below recommended resolution.")

        resolutions = [diagnostic.resolution.minimum_ppi for diagnostic in diagnostics]

        self.write()

        self._write_fields(
            (
                (
                    "Minimum raster resolution",
                    f"{min(resolutions):.1f} PPI",
                ),
                (
                    "Maximum raster resolution",
                    f"{max(resolutions):.1f} PPI",
                ),
                (
                    "Mean raster resolution",
                    f"{mean(resolutions):.1f} PPI",
                ),
            )
        )

    def build_summary(
        self,
        *,
        output_path: Path,
        total_pages: int,
        artwork_count: int,
        file_size: int,
        elapsed_seconds: float,
        pre_validation: ValidationResult,
        post_validation: ValidationResult,
    ) -> None:
        """Display the overall outcome of a completed build."""
        pre_warnings = len(pre_validation.warnings)
        post_warnings = len(post_validation.warnings)

        total_warnings = pre_warnings + post_warnings

        total_errors = len(pre_validation.errors) + len(post_validation.errors)

        successful = pre_validation.is_valid and post_validation.is_valid

        heading = "BUILD SUCCESSFUL" if successful else "BUILD FAILED"

        heading_style = AnsiStyle.GREEN if successful else AnsiStyle.RED

        self.write()

        self.write(
            self.style(
                heading,
                AnsiStyle.BOLD,
                heading_style,
            )
        )

        if successful:
            self.write("Interior PDF generated and validated.")
        else:
            self.write("Interior PDF did not pass validation.")

        self.write()

        self._write_fields(
            (
                ("Expected pages", str(total_pages)),
                ("Artwork placements", str(artwork_count)),
                (
                    "File size",
                    f"{file_size / BYTES_PER_MEBIBYTE:.2f} MiB",
                ),
                (
                    "Generation time",
                    f"{elapsed_seconds:.2f} seconds",
                ),
            )
        )

        self.write()

        self._write_fields(
            (
                ("Pre-generation warnings", str(pre_warnings)),
                ("Post-generation warnings", str(post_warnings)),
            )
        )

        warning_style = AnsiStyle.YELLOW if total_warnings else AnsiStyle.GREEN

        error_style = AnsiStyle.RED if total_errors else AnsiStyle.GREEN

        self.write(
            self.style(
                f"{'Total warnings:':<28}{total_warnings}",
                warning_style,
            )
        )

        self.write(
            self.style(
                f"{'Total errors:':<28}{total_errors}",
                error_style,
            )
        )

        self.write()

        if not successful:
            self.error("Build completed with validation errors.")
            self.write("The generated PDF was not published.")
        elif total_warnings:
            self.warning("Build completed with warnings.")
        else:
            self.success("Build completed without warnings.")

        self.write()

        if successful:
            self.write(f"Output: {output_path}")
        else:
            self.write(f"Output not replaced: {output_path}")
