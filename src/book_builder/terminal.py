import os
import sys
from enum import StrEnum
from typing import TextIO

from book_builder.models import BookMetadata
from book_builder.validation import (
    ValidationResult,
    ValidationSeverity,
)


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
