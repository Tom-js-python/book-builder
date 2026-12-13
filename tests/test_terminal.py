from io import StringIO
from unittest.mock import Mock

import pytest

from book_builder.models import (
    BookMetadata,
    IllustrationFormat,
    TrimSize,
)
from book_builder.terminal import AnsiStyle, Terminal
from book_builder.validation import ValidationResult


@pytest.fixture(autouse=True)
def clean_terminal_environment(monkeypatch):
    """Prevent the host environment from affecting tests."""
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.delenv("TERM", raising=False)


@pytest.fixture
def interactive_stream():
    """Create a text stream simulating an interactive terminal."""
    stream = StringIO()
    stream.isatty = Mock(return_value=True)

    return stream


@pytest.fixture
def metadata():
    """Create fictional metadata for presentation tests."""
    return BookMetadata.model_construct(
        main_title="The Enchanted Forest",
        subtitle="A Story and Colouring Book",
        author="Example Author",
        format="Paperback",
        trim_size=TrimSize(
            width=8.5,
            height=11,
        ),
        interior_ink="Black and White",
        bleed=False,
        total_page_count=8,
        story_page_count=3,
        interior_font="Nunito",
        illustration_format=IllustrationFormat.SVG,
        illustration_printing="Single-Sided",
    )


def test_terminal_uses_standard_output(capsys):
    terminal = Terminal()

    terminal.write("Example output")

    captured = capsys.readouterr()

    assert captured.out == "Example output\n"


def test_terminal_with_noninteractive_stream():
    terminal = Terminal(stream=StringIO())

    assert not terminal.is_interactive
    assert not terminal.use_color


def test_terminal_with_interactive_stream(interactive_stream):
    terminal = Terminal(stream=interactive_stream)

    assert terminal.is_interactive
    assert terminal.use_color


def test_terminal_with_no_color_argument(interactive_stream):
    terminal = Terminal(
        stream=interactive_stream,
        no_color=True,
    )

    assert terminal.is_interactive
    assert not terminal.use_color


@pytest.mark.parametrize("value", ["1", "true", "yes", "0"])
def test_terminal_with_no_color_environment(
    interactive_stream,
    monkeypatch,
    value,
):
    monkeypatch.setenv("NO_COLOR", value)

    terminal = Terminal(stream=interactive_stream)

    assert not terminal.use_color


def test_terminal_with_empty_no_color_environment(
    interactive_stream,
    monkeypatch,
):
    monkeypatch.setenv("NO_COLOR", "")

    terminal = Terminal(stream=interactive_stream)

    assert terminal.use_color


def test_terminal_with_dumb_terminal(
    interactive_stream,
    monkeypatch,
):
    monkeypatch.setenv("TERM", "dumb")

    terminal = Terminal(stream=interactive_stream)

    assert not terminal.use_color


def test_terminal_with_supported_terminal(
    interactive_stream,
    monkeypatch,
):
    monkeypatch.setenv("TERM", "xterm-256color")

    terminal = Terminal(stream=interactive_stream)

    assert terminal.use_color


def test_style_without_color():
    terminal = Terminal(stream=StringIO())

    result = terminal.style(
        "Example",
        AnsiStyle.GREEN,
    )

    assert result == "Example"


def test_style_without_styles(interactive_stream):
    terminal = Terminal(stream=interactive_stream)

    assert terminal.style("Example") == "Example"


def test_style_with_single_style(interactive_stream):
    terminal = Terminal(stream=interactive_stream)

    result = terminal.style(
        "Example",
        AnsiStyle.GREEN,
    )

    assert result == "\033[32mExample\033[0m"


def test_style_with_multiple_styles(interactive_stream):
    terminal = Terminal(stream=interactive_stream)

    result = terminal.style(
        "Example",
        AnsiStyle.BOLD,
        AnsiStyle.CYAN,
    )

    assert result == "\033[1m\033[36mExample\033[0m"


def test_write():
    stream = StringIO()
    terminal = Terminal(stream=stream)

    terminal.write("First line")
    terminal.write()
    terminal.write("Second line")

    assert stream.getvalue() == ("First line\n\nSecond line\n")


def test_separator():
    stream = StringIO()
    terminal = Terminal(stream=stream)

    terminal.separator()

    assert stream.getvalue() == "-" * 60 + "\n"


def test_colored_separator(interactive_stream):
    terminal = Terminal(stream=interactive_stream)

    terminal.separator()

    assert interactive_stream.getvalue() == (f"\033[2m{'-' * 60}\033[0m\n")


def test_section():
    stream = StringIO()
    terminal = Terminal(stream=stream)

    terminal.section(1, 4, "Validating book")

    assert stream.getvalue() == ("\n[1/4] VALIDATING BOOK\n")


def test_colored_section(interactive_stream):
    terminal = Terminal(stream=interactive_stream)

    terminal.section(2, 4, "Generating interior")

    assert interactive_stream.getvalue() == (
        "\n\033[1m\033[36m[2/4] GENERATING INTERIOR\033[0m\n"
    )


def test_application_header():
    stream = StringIO()
    terminal = Terminal(stream=stream)

    terminal.application_header("0.1.0")

    assert stream.getvalue() == (f"BOOK BUILDER\nVersion 0.1.0\n{'-' * 60}\n")


def test_colored_application_header(interactive_stream):
    terminal = Terminal(stream=interactive_stream)

    terminal.application_header("0.1.0")

    output = interactive_stream.getvalue()

    assert "\033[1m\033[36mBOOK BUILDER\033[0m" in output

    assert "\033[2mVersion 0.1.0\033[0m" in output


def test_book_summary(metadata):
    stream = StringIO()
    terminal = Terminal(stream=stream)

    terminal.book_summary(metadata)

    assert stream.getvalue() == (
        "The Enchanted Forest\n"
        "A Story and Colouring Book\n"
        "\n"
        "Author:         Example Author\n"
        "Format:         Paperback\n"
        "Trim size:      8.5 x 11 inches\n"
        "Interior:       Black and White\n"
        "Bleed:          No bleed\n"
        "Total pages:    8\n"
        "Story pages:    3\n"
        "Interior font:  Nunito\n"
        "Illustrations:  SVG / Single-sided\n"
        f"{'-' * 60}\n"
    )


def test_book_summary_without_subtitle(metadata):
    stream = StringIO()
    terminal = Terminal(stream=stream)

    metadata.subtitle = None

    terminal.book_summary(metadata)

    output = stream.getvalue()

    assert output.startswith("The Enchanted Forest\n\n")

    assert "A Story and Colouring Book" not in output


def test_book_summary_with_bleed(metadata):
    stream = StringIO()
    terminal = Terminal(stream=stream)

    metadata.bleed = True

    terminal.book_summary(metadata)

    assert "Bleed:          Bleed\n" in stream.getvalue()


def test_book_summary_with_png_illustrations(metadata):
    stream = StringIO()
    terminal = Terminal(stream=stream)

    metadata.illustration_format = IllustrationFormat.PNG

    terminal.book_summary(metadata)

    assert "Illustrations:  PNG / Single-sided\n" in stream.getvalue()


def test_book_summary_with_double_sided_printing(metadata):
    stream = StringIO()
    terminal = Terminal(stream=stream)

    metadata.illustration_printing = "Double-Sided"

    terminal.book_summary(metadata)

    assert "Illustrations:  SVG / Double-sided\n" in stream.getvalue()


def test_colored_book_summary(
    metadata,
    interactive_stream,
):
    terminal = Terminal(stream=interactive_stream)

    terminal.book_summary(metadata)

    output = interactive_stream.getvalue()

    assert "\033[1mThe Enchanted Forest\033[0m" in output

    assert "\033[2mA Story and Colouring Book\033[0m" in output

    assert "\033[2mAuthor:         \033[0mExample Author" in output


@pytest.mark.parametrize(
    ("method", "prefix"),
    [
        ("success", "[OK]"),
        ("warning", "[WARNING]"),
        ("error", "[ERROR]"),
    ],
)
def test_status_message(method, prefix):
    stream = StringIO()
    terminal = Terminal(stream=stream)

    getattr(terminal, method)("Example message")

    assert stream.getvalue() == (f"{prefix} Example message\n")


@pytest.mark.parametrize(
    ("method", "prefix", "color"),
    [
        ("success", "[OK]", "\033[32m"),
        ("warning", "[WARNING]", "\033[33m"),
        ("error", "[ERROR]", "\033[31m"),
    ],
)
def test_colored_status_message(
    interactive_stream,
    method,
    prefix,
    color,
):
    terminal = Terminal(stream=interactive_stream)

    getattr(terminal, method)("Example message")

    assert interactive_stream.getvalue() == (
        f"{color}{prefix} Example message\033[0m\n"
    )


def test_validation_report_without_issues():
    stream = StringIO()
    terminal = Terminal(stream=stream)
    result = ValidationResult()

    terminal.validation_report(result)

    assert stream.getvalue() == ("[OK] Validation passed.\n\nErrors: 0\nWarnings: 0\n")


def test_validation_report_with_warning():
    stream = StringIO()
    terminal = Terminal(stream=stream)
    result = ValidationResult()

    result.add_warning("ISBN not yet assigned.")

    terminal.validation_report(result)

    assert stream.getvalue() == (
        "[WARNING] ISBN not yet assigned.\n"
        "[OK] Validation passed.\n"
        "\n"
        "Errors: 0\n"
        "Warnings: 1\n"
    )


def test_validation_report_with_error():
    stream = StringIO()
    terminal = Terminal(stream=stream)
    result = ValidationResult()

    result.add_error("Missing illustration.")

    terminal.validation_report(result)

    assert stream.getvalue() == (
        "[ERROR] Missing illustration.\n"
        "[ERROR] Validation failed.\n"
        "\n"
        "Errors: 1\n"
        "Warnings: 0\n"
    )


def test_validation_report_with_multiple_issues():
    stream = StringIO()
    terminal = Terminal(stream=stream)
    result = ValidationResult()

    result.add_warning("First warning.")
    result.add_error("First error.")
    result.add_warning("Second warning.")
    result.add_error("Second error.")

    terminal.validation_report(result)

    assert stream.getvalue() == (
        "[WARNING] First warning.\n"
        "[ERROR] First error.\n"
        "[WARNING] Second warning.\n"
        "[ERROR] Second error.\n"
        "[ERROR] Validation failed.\n"
        "\n"
        "Errors: 2\n"
        "Warnings: 2\n"
    )


def test_validation_report_with_custom_success_message():
    stream = StringIO()
    terminal = Terminal(stream=stream)

    terminal.validation_report(
        ValidationResult(),
        success_message="PDF validation passed.",
    )

    assert "[OK] PDF validation passed." in stream.getvalue()


def test_validation_report_with_custom_failure_message():
    stream = StringIO()
    terminal = Terminal(stream=stream)
    result = ValidationResult()

    result.add_error("Incorrect page count.")

    terminal.validation_report(
        result,
        failure_message="PDF validation failed.",
    )

    assert "[ERROR] PDF validation failed." in stream.getvalue()


def test_colored_validation_report_without_issues(
    interactive_stream,
):
    terminal = Terminal(stream=interactive_stream)

    terminal.validation_report(ValidationResult())

    output = interactive_stream.getvalue()

    assert "\033[32mErrors: 0\033[0m" in output
    assert "\033[32mWarnings: 0\033[0m" in output


def test_colored_validation_report_with_issues(
    interactive_stream,
):
    terminal = Terminal(stream=interactive_stream)
    result = ValidationResult()

    result.add_error("Missing illustration.")
    result.add_warning("ISBN not yet assigned.")

    terminal.validation_report(result)

    output = interactive_stream.getvalue()

    assert "\033[31mErrors: 1\033[0m" in output
    assert "\033[33mWarnings: 1\033[0m" in output
