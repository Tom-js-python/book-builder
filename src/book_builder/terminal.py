import os
import sys
from enum import StrEnum
from pathlib import Path
from typing import TextIO

from book_builder.models import BookMetadata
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
        self.success("Interior PDF saved.")
        self.write()

        file_size_mib = file_size / BYTES_PER_MEBIBYTE

        fields = (
            ("File", str(output_path)),
            ("File size", f"{file_size_mib:.2f} MiB"),
            ("Generation time", f"{elapsed_seconds:.2f} seconds"),
        )

        for label, value in fields:
            padded_label = f"{label + ':':<18}"

            self.write(f"{self.style(padded_label, AnsiStyle.DIM)}{value}")
