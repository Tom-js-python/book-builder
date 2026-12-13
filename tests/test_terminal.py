from io import StringIO
from pathlib import Path
from unittest.mock import Mock

import pytest

from book_builder.image_processing import (
    ArtworkDiagnostic,
    ImageDiagnostic,
    ImagePlacement,
    ImageResolution,
    SvgDiagnostic,
)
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


@pytest.fixture
def make_svg_diagnostic():
    """Create fictional SVG artwork diagnostics."""

    def factory(
        *,
        filename="Image01.svg",
        page_number=3,
        contains_image_elements=False,
    ):
        return SvgDiagnostic(
            path=Path(filename),
            page_number=page_number,
            placement=ImagePlacement(
                x=36,
                y=36,
                width=540,
                height=576,
            ),
            contains_image_elements=contains_image_elements,
        )

    return factory


@pytest.fixture
def make_raster_diagnostic():
    """Create fictional raster artwork diagnostics."""

    def factory(
        *,
        filename="ExamplePhoto.png",
        page_number=9,
        horizontal_ppi=300.0,
        vertical_ppi=300.0,
    ):
        return ImageDiagnostic(
            path=Path(filename),
            page_number=page_number,
            placement=ImagePlacement(
                x=36,
                y=36,
                width=432,
                height=216,
            ),
            pixel_width=round(horizontal_ppi * 6),
            pixel_height=round(vertical_ppi * 3),
            resolution=ImageResolution(
                horizontal_ppi=horizontal_ppi,
                vertical_ppi=vertical_ppi,
            ),
        )

    return factory


@pytest.fixture
def build_summary_arguments(tmp_path):
    """Provide common arguments for build summary tests."""
    return {
        "output_path": tmp_path / "interior.pdf",
        "total_pages": 8,
        "artwork_count": 4,
        "file_size": 2 * 1024**2,
        "elapsed_seconds": 2.5,
        "pre_validation": ValidationResult(),
        "post_validation": ValidationResult(),
    }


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


def test_live_progress_with_interactive_terminal(
    interactive_stream,
):
    terminal = Terminal(stream=interactive_stream)

    assert terminal.use_live_progress


def test_live_progress_without_color(interactive_stream):
    terminal = Terminal(
        stream=interactive_stream,
        no_color=True,
    )

    assert terminal.use_live_progress
    assert not terminal.use_color


def test_live_progress_with_noninteractive_stream():
    terminal = Terminal(stream=StringIO())

    assert not terminal.use_live_progress


def test_live_progress_with_dumb_terminal(
    interactive_stream,
    monkeypatch,
):
    monkeypatch.setenv("TERM", "dumb")

    terminal = Terminal(stream=interactive_stream)

    assert not terminal.use_live_progress


@pytest.mark.parametrize("total", [0, -1])
def test_progress_with_invalid_total(total):
    terminal = Terminal(stream=StringIO())

    with pytest.raises(
        ValueError,
        match="Progress total must be positive",
    ):
        terminal.update_progress(0, total)


@pytest.mark.parametrize("completed", [-1, 11])
def test_progress_with_invalid_completed_pages(completed):
    terminal = Terminal(stream=StringIO())

    with pytest.raises(
        ValueError,
        match="Completed pages must be between zero and total",
    ):
        terminal.update_progress(completed, 10)


@pytest.mark.parametrize(
    ("completed", "total", "filled", "percentage"),
    [
        (0, 10, 0, 0),
        (1, 10, 3, 10),
        (5, 10, 15, 50),
        (34, 46, 22, 73),
        (10, 10, 30, 100),
    ],
)
def test_interactive_progress_bar(
    interactive_stream,
    completed,
    total,
    filled,
    percentage,
):
    terminal = Terminal(
        stream=interactive_stream,
        no_color=True,
    )

    terminal.update_progress(completed, total)

    bar = "=" * filled + " " * (30 - filled)

    expected = f"\r[{bar}] {percentage:3d}%  {completed:>{len(str(total))}}/{total}"

    if completed == total:
        expected += "\nAll pages generated. Saving PDF...\n"

    assert interactive_stream.getvalue() == expected


def test_colored_progress_bar(interactive_stream):
    terminal = Terminal(stream=interactive_stream)

    terminal.update_progress(5, 10)

    bar = "=" * 15 + " " * 15

    assert interactive_stream.getvalue() == (f"\r\033[32m[{bar}]  50%   5/10\033[0m")


def test_live_progress_flushes_output(interactive_stream):
    interactive_stream.flush = Mock()

    terminal = Terminal(stream=interactive_stream)

    terminal.update_progress(1, 10)

    interactive_stream.flush.assert_called_once_with()


def test_live_progress_updates_current_line(
    interactive_stream,
):
    terminal = Terminal(
        stream=interactive_stream,
        no_color=True,
    )

    terminal.start_progress(10)
    terminal.update_progress(1, 10)
    terminal.update_progress(2, 10)

    output = interactive_stream.getvalue()

    assert output.count("\r") == 3
    assert "\n" not in output
    assert "\033" not in output
    assert output.endswith(" 20%   2/10")


def test_redirected_progress_reports_quarter_intervals():
    stream = StringIO()
    terminal = Terminal(stream=stream)

    terminal.start_progress(46)

    for completed in range(1, 47):
        terminal.update_progress(completed, 46)

    assert stream.getvalue() == (
        "Pages completed: 0/46 (0%)\n"
        "Pages completed: 12/46 (26%)\n"
        "Pages completed: 23/46 (50%)\n"
        "Pages completed: 35/46 (76%)\n"
        "Pages completed: 46/46 (100%)\n"
        "All pages generated. Saving PDF...\n"
    )


def test_redirected_progress_with_small_total():
    stream = StringIO()
    terminal = Terminal(stream=stream)

    terminal.start_progress(2)
    terminal.update_progress(1, 2)
    terminal.update_progress(2, 2)

    assert stream.getvalue() == (
        "Pages completed: 0/2 (0%)\n"
        "Pages completed: 1/2 (50%)\n"
        "Pages completed: 2/2 (100%)\n"
        "All pages generated. Saving PDF...\n"
    )


def test_redirected_progress_has_no_control_sequences():
    stream = StringIO()
    terminal = Terminal(stream=stream)

    terminal.start_progress(10)
    terminal.update_progress(5, 10)
    terminal.update_progress(10, 10)

    output = stream.getvalue()

    assert "\r" not in output
    assert "\033" not in output


def test_start_progress_resets_reporting_intervals():
    stream = StringIO()
    terminal = Terminal(stream=stream)

    terminal.start_progress(10)
    terminal.update_progress(10, 10)

    terminal.start_progress(10)

    assert stream.getvalue().count("Pages completed: 0/10 (0%)") == 2


def test_finish_active_progress(interactive_stream):
    terminal = Terminal(
        stream=interactive_stream,
        no_color=True,
    )

    terminal.start_progress(10)
    terminal.update_progress(3, 10)
    terminal.finish_progress()

    assert interactive_stream.getvalue().endswith(" 30%   3/10\n")


def test_finish_inactive_progress(interactive_stream):
    terminal = Terminal(stream=interactive_stream)

    terminal.finish_progress()

    assert interactive_stream.getvalue() == ""


def test_finish_progress_is_idempotent(interactive_stream):
    terminal = Terminal(stream=interactive_stream)

    terminal.start_progress(10)
    terminal.finish_progress()

    original_output = interactive_stream.getvalue()

    terminal.finish_progress()

    assert interactive_stream.getvalue() == original_output


def test_completed_progress_does_not_add_extra_newline(
    interactive_stream,
):
    terminal = Terminal(stream=interactive_stream)

    terminal.start_progress(10)
    terminal.update_progress(10, 10)

    original_output = interactive_stream.getvalue()

    terminal.finish_progress()

    assert interactive_stream.getvalue() == original_output


def test_finish_redirected_progress():
    stream = StringIO()
    terminal = Terminal(stream=stream)

    terminal.start_progress(10)
    terminal.finish_progress()

    assert stream.getvalue() == ("Pages completed: 0/10 (0%)\n")


def test_generation_summary(tmp_path):
    stream = StringIO()
    terminal = Terminal(stream=stream)

    output_path = tmp_path / "interior.pdf"

    terminal.generation_summary(
        output_path=output_path,
        file_size=2 * 1024**2,
        elapsed_seconds=3.456,
    )

    assert stream.getvalue() == (
        "[OK] Temporary interior PDF saved.\n"
        "\n"
        f"{'Temporary file:':<18}{output_path}\n"
        "File size:        2.00 MiB\n"
        "Generation time:  3.46 seconds\n"
    )


def test_colored_generation_summary(
    interactive_stream,
    tmp_path,
):
    terminal = Terminal(stream=interactive_stream)

    terminal.generation_summary(
        output_path=tmp_path / "interior.pdf",
        file_size=1024**2,
        elapsed_seconds=1.25,
    )

    output = interactive_stream.getvalue()

    assert "\033[32m[OK] Temporary interior PDF saved.\033[0m" in output

    assert "\033[2mFile size:        \033[0m1.00 MiB" in output


def test_artwork_report_without_diagnostics():
    stream = StringIO()
    terminal = Terminal(stream=stream)

    terminal.artwork_report([])

    output = stream.getvalue()

    assert "Total artwork placements:   0" in output
    assert "SVG illustrations:          0" in output
    assert "Raster images:              0" in output

    assert "No artwork diagnostics recorded." in output
    assert "Raster artwork inspection" not in output
    assert "[OK]" not in output


def test_artwork_report_with_svg_only(
    make_svg_diagnostic,
):
    stream = StringIO()
    terminal = Terminal(stream=stream)

    diagnostics = [
        make_svg_diagnostic(),
        make_svg_diagnostic(
            filename="Image02.svg",
            page_number=5,
        ),
    ]

    terminal.artwork_report(diagnostics)

    output = stream.getvalue()

    assert "Total artwork placements:   2" in output
    assert "SVG illustrations:          2" in output
    assert "Raster images:              0" in output

    assert "SVG artwork: 100.0%" in output

    assert "[OK] No image elements found in 2 SVG sources." in output

    assert "Raster artwork inspection" not in output
    assert "Minimum raster resolution" not in output


def test_artwork_report_with_raster_only(
    make_raster_diagnostic,
):
    stream = StringIO()
    terminal = Terminal(stream=stream)

    terminal.artwork_report([make_raster_diagnostic()])

    output = stream.getvalue()

    assert "Total artwork placements:   1" in output
    assert "SVG illustrations:          0" in output
    assert "Raster images:              1" in output

    assert "Raster artwork: 100.0%" in output

    assert "No image elements found" not in output
    assert "Raster artwork inspection" in output
    assert "Page 9 - ExamplePhoto.png" in output

    assert "1800 x 900" in output
    assert "6.00 x 3.00 inches" in output
    assert "300.0 PPI" in output

    assert "[OK] Meets recommended resolution." in output


def test_artwork_report_with_mixed_artwork(
    make_svg_diagnostic,
    make_raster_diagnostic,
):
    stream = StringIO()
    terminal = Terminal(stream=stream)

    diagnostics = [
        make_svg_diagnostic(),
        make_svg_diagnostic(
            filename="Image02.svg",
            page_number=5,
        ),
        make_raster_diagnostic(),
    ]

    terminal.artwork_report(diagnostics)

    output = stream.getvalue()

    assert "Total artwork placements:   3" in output
    assert "SVG illustrations:          2" in output
    assert "Raster images:              1" in output

    assert "SVG artwork: 66.7%" in output
    assert "Raster artwork: 33.3%" in output

    assert "No image elements found in 2 SVG sources." in output
    assert "Page 9 - ExamplePhoto.png" in output


def test_artwork_report_with_svg_image_elements(
    make_svg_diagnostic,
):
    stream = StringIO()
    terminal = Terminal(stream=stream)

    diagnostics = [
        make_svg_diagnostic(),
        make_svg_diagnostic(
            filename="Image02.svg",
            page_number=5,
            contains_image_elements=True,
        ),
    ]

    terminal.artwork_report(diagnostics)

    output = stream.getvalue()

    assert "[WARNING] 1 of 2 SVG sources contain image elements." in output

    assert "Page 5 - Image02.svg" in output
    assert "Page 3 - Image01.svg" not in output

    assert "No image elements found" not in output


def test_artwork_report_with_multiple_svg_warnings(
    make_svg_diagnostic,
):
    stream = StringIO()
    terminal = Terminal(stream=stream)

    diagnostics = [
        make_svg_diagnostic(
            contains_image_elements=True,
        ),
        make_svg_diagnostic(
            filename="Image02.svg",
            page_number=5,
            contains_image_elements=True,
        ),
    ]

    terminal.artwork_report(diagnostics)

    output = stream.getvalue()

    assert "[WARNING] 2 of 2 SVG sources contain image elements." in output

    assert "Page 3 - Image01.svg" in output
    assert "Page 5 - Image02.svg" in output


@pytest.mark.parametrize(
    ("horizontal_ppi", "vertical_ppi"),
    [
        (300.0, 300.0),
        (450.0, 450.0),
        (600.0, 300.0),
        (300.0, 600.0),
    ],
)
def test_artwork_report_with_sufficient_resolution(
    make_raster_diagnostic,
    horizontal_ppi,
    vertical_ppi,
):
    stream = StringIO()
    terminal = Terminal(stream=stream)

    terminal.artwork_report(
        [
            make_raster_diagnostic(
                horizontal_ppi=horizontal_ppi,
                vertical_ppi=vertical_ppi,
            )
        ]
    )

    output = stream.getvalue()

    assert "[OK] Meets recommended resolution." in output
    assert "[WARNING]" not in output


@pytest.mark.parametrize(
    ("horizontal_ppi", "vertical_ppi"),
    [
        (150.0, 150.0),
        (248.3, 248.3),
        (200.0, 400.0),
        (400.0, 200.0),
        (299.5, 300.0),
    ],
)
def test_artwork_report_with_insufficient_resolution(
    make_raster_diagnostic,
    horizontal_ppi,
    vertical_ppi,
):
    stream = StringIO()
    terminal = Terminal(stream=stream)

    terminal.artwork_report(
        [
            make_raster_diagnostic(
                horizontal_ppi=horizontal_ppi,
                vertical_ppi=vertical_ppi,
            )
        ]
    )

    output = stream.getvalue()

    expected_ppi = min(horizontal_ppi, vertical_ppi)

    assert f"{expected_ppi:.1f} PPI" in output

    assert "[WARNING] Below recommended resolution." in output

    assert "Meets recommended resolution." not in output


def test_artwork_report_resolution_statistics(
    make_raster_diagnostic,
):
    stream = StringIO()
    terminal = Terminal(stream=stream)

    diagnostics = [
        make_raster_diagnostic(
            filename="Photo01.png",
            horizontal_ppi=150.0,
            vertical_ppi=200.0,
        ),
        make_raster_diagnostic(
            filename="Photo02.png",
            horizontal_ppi=300.0,
            vertical_ppi=300.0,
        ),
        make_raster_diagnostic(
            filename="Photo03.png",
            horizontal_ppi=450.0,
            vertical_ppi=500.0,
        ),
    ]

    terminal.artwork_report(diagnostics)

    output = stream.getvalue()

    assert f"{'Minimum raster resolution:':<28}150.0 PPI" in output

    assert f"{'Maximum raster resolution:':<28}450.0 PPI" in output

    assert f"{'Mean raster resolution:':<28}300.0 PPI" in output

    assert output.count("[WARNING] Below recommended resolution.") == 1

    assert output.count("[OK] Meets recommended resolution.") == 2


def test_artwork_report_with_unclassified_artwork():
    stream = StringIO()
    terminal = Terminal(stream=stream)

    diagnostic = ArtworkDiagnostic(
        path=Path("UnknownArtwork.dat"),
        page_number=3,
        placement=ImagePlacement(
            x=36,
            y=36,
            width=100,
            height=100,
        ),
    )

    terminal.artwork_report([diagnostic])

    output = stream.getvalue()

    assert f"{'Unclassified artwork:':<28}1" in output

    assert "No artwork diagnostics recorded." not in output
    assert "Raster artwork inspection" not in output
    assert "No image elements found" not in output


def test_colored_artwork_report(
    interactive_stream,
    make_svg_diagnostic,
    make_raster_diagnostic,
):
    terminal = Terminal(stream=interactive_stream)

    terminal.artwork_report(
        [
            make_svg_diagnostic(),
            make_raster_diagnostic(
                horizontal_ppi=200.0,
                vertical_ppi=200.0,
            ),
        ]
    )

    output = interactive_stream.getvalue()

    assert "\033[32m[OK] No image elements found in 1 SVG sources.\033[0m" in output

    assert "\033[33m[WARNING] Below recommended resolution.\033[0m" in output

    assert "\033[1mRaster artwork inspection\033[0m" in output


def test_build_summary_without_issues(
    build_summary_arguments,
):
    stream = StringIO()
    terminal = Terminal(stream=stream)

    terminal.build_summary(**build_summary_arguments)

    output = stream.getvalue()

    assert "BUILD SUCCESSFUL" in output
    assert "Interior PDF generated and validated." in output

    assert f"{'Expected pages:':<28}8" in output
    assert f"{'Artwork placements:':<28}4" in output
    assert f"{'File size:':<28}2.00 MiB" in output

    assert f"{'Generation time:':<28}2.50 seconds" in output

    assert f"{'Total warnings:':<28}0" in output
    assert f"{'Total errors:':<28}0" in output

    assert "[OK] Build completed without warnings." in output

    assert f"Output: {build_summary_arguments['output_path']}" in output

    assert "BUILD FAILED" not in output


@pytest.mark.parametrize(
    ("pre_count", "post_count"),
    [
        (1, 0),
        (0, 1),
        (1, 1),
        (2, 3),
    ],
)
def test_build_summary_with_warnings(
    build_summary_arguments,
    pre_count,
    post_count,
):
    stream = StringIO()
    terminal = Terminal(stream=stream)

    pre_validation = build_summary_arguments["pre_validation"]

    post_validation = build_summary_arguments["post_validation"]

    for index in range(pre_count):
        pre_validation.add_warning(f"Pre-generation warning {index}.")

    for index in range(post_count):
        post_validation.add_warning(f"Post-generation warning {index}.")

    terminal.build_summary(**build_summary_arguments)

    output = stream.getvalue()

    assert "BUILD SUCCESSFUL" in output

    assert f"{'Pre-generation warnings:':<28}{pre_count}" in output

    assert f"{'Post-generation warnings:':<28}{post_count}" in output

    assert f"{'Total warnings:':<28}{pre_count + post_count}" in output

    assert f"{'Total errors:':<28}0" in output

    assert "[WARNING] Build completed with warnings." in output

    assert "Build completed without warnings." not in output


@pytest.mark.parametrize(
    ("pre_count", "post_count"),
    [
        (1, 0),
        (0, 1),
        (1, 1),
        (2, 3),
    ],
)
def test_build_summary_with_errors(
    build_summary_arguments,
    pre_count,
    post_count,
):
    stream = StringIO()
    terminal = Terminal(stream=stream)

    pre_validation = build_summary_arguments["pre_validation"]

    post_validation = build_summary_arguments["post_validation"]

    for index in range(pre_count):
        pre_validation.add_error(f"Pre-generation error {index}.")

    for index in range(post_count):
        post_validation.add_error(f"Post-generation error {index}.")

    terminal.build_summary(**build_summary_arguments)

    output = stream.getvalue()

    assert "BUILD FAILED" in output
    assert "Interior PDF did not pass validation." in output

    assert f"{'Total errors:':<28}{pre_count + post_count}" in output

    assert "[ERROR] Build completed with validation errors." in output

    assert "The generated PDF was not published." in output

    assert "BUILD SUCCESSFUL" not in output


def test_build_summary_with_errors_and_warnings(
    build_summary_arguments,
):
    stream = StringIO()
    terminal = Terminal(stream=stream)

    pre_validation = build_summary_arguments["pre_validation"]

    post_validation = build_summary_arguments["post_validation"]

    pre_validation.add_warning("ISBN not assigned.")
    post_validation.add_warning("Low raster resolution.")
    post_validation.add_error("Incorrect page count.")

    terminal.build_summary(**build_summary_arguments)

    output = stream.getvalue()

    assert "BUILD FAILED" in output

    assert f"{'Total warnings:':<28}2" in output
    assert f"{'Total errors:':<28}1" in output

    assert "Build completed with validation errors." in output


def test_colored_successful_build_summary(
    interactive_stream,
    build_summary_arguments,
):
    terminal = Terminal(stream=interactive_stream)

    terminal.build_summary(**build_summary_arguments)

    output = interactive_stream.getvalue()

    assert "\033[1m\033[32mBUILD SUCCESSFUL\033[0m" in output

    assert f"\033[32m{'Total warnings:':<28}0\033[0m" in output

    assert f"\033[32m{'Total errors:':<28}0\033[0m" in output


def test_colored_failed_build_summary(
    interactive_stream,
    build_summary_arguments,
):
    terminal = Terminal(stream=interactive_stream)

    post_validation = build_summary_arguments["post_validation"]

    post_validation.add_warning("Low raster resolution.")
    post_validation.add_error("Incorrect page count.")

    terminal.build_summary(**build_summary_arguments)

    output = interactive_stream.getvalue()

    assert "\033[1m\033[31mBUILD FAILED\033[0m" in output

    assert f"\033[33m{'Total warnings:':<28}1\033[0m" in output

    assert f"\033[31m{'Total errors:':<28}1\033[0m" in output
