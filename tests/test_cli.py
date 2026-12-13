from dataclasses import FrozenInstanceError
from importlib.metadata import version
from pathlib import Path
from unittest.mock import Mock

import pytest

from book_builder.cli import (
    BuildPaths,
    ExitCode,
    create_parser,
    main,
    resolve_paths,
)
from book_builder.image_processing import (
    ImageDiagnostic,
    ImagePlacement,
    ImageResolution,
    SvgDiagnostic,
)
from book_builder.models import (
    Book,
    BookMetadata,
    IllustrationFormat,
    TrimSize,
)
from book_builder.validation import ValidationResult


@pytest.fixture
def mock_book_workflow(monkeypatch):
    """Provide fictional book data and mocked validation."""
    metadata = BookMetadata.model_construct(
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

    book = Book.model_construct(metadata=metadata)

    result = ValidationResult()

    mock_load = Mock(return_value=book)
    mock_validate = Mock(return_value=result)

    monkeypatch.setattr(
        "book_builder.cli.load_book",
        mock_load,
    )

    monkeypatch.setattr(
        "book_builder.cli.validate_book",
        mock_validate,
    )

    def mock_render_interior(
        *,
        book,
        book_dir,
        fonts_dir,
        output_path,
        on_page_complete,
        on_image_placed,
    ):
        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        for page_number in range(
            1,
            book.metadata.total_page_count + 1,
        ):
            on_page_complete(page_number)

        output_path.write_bytes(b"Example PDF data")

        return output_path

    monkeypatch.setattr(
        "book_builder.cli.render_interior",
        Mock(side_effect=mock_render_interior),
    )

    monkeypatch.setattr(
        "book_builder.cli.validate_generated_pdf",
        Mock(return_value=ValidationResult()),
    )

    return book, result, mock_load, mock_validate


@pytest.fixture
def mock_post_validation(
    monkeypatch,
    mock_book_workflow,
):
    """Provide a configurable post-generation validation result."""
    result = ValidationResult()

    mock_validate = Mock(return_value=result)

    monkeypatch.setattr(
        "book_builder.cli.validate_generated_pdf",
        mock_validate,
    )

    return result, mock_validate


def test_create_parser_program_name():
    parser = create_parser()

    assert parser.prog == "book-builder"


def test_parse_required_book_directory():
    parser = create_parser()

    args = parser.parse_args(["../Books/MyBook"])

    assert args.book_dir == Path("../Books/MyBook")
    assert args.fonts_dir is None
    assert args.output is None


def test_parse_fonts_directory():
    parser = create_parser()

    args = parser.parse_args(
        [
            "../Books/MyBook",
            "--fonts-dir",
            "../custom-fonts",
        ]
    )

    assert args.book_dir == Path("../Books/MyBook")
    assert args.fonts_dir == Path("../custom-fonts")
    assert args.output is None


def test_parse_output_path():
    parser = create_parser()

    args = parser.parse_args(
        [
            "../Books/MyBook",
            "--output",
            "custom-interior.pdf",
        ]
    )

    assert args.book_dir == Path("../Books/MyBook")
    assert args.fonts_dir is None
    assert args.output == Path("custom-interior.pdf")


def test_parse_all_arguments():
    parser = create_parser()

    args = parser.parse_args(
        [
            "../Books/MyBook",
            "--fonts-dir",
            "../custom-fonts",
            "--output",
            "custom-interior.pdf",
        ]
    )

    assert args.book_dir == Path("../Books/MyBook")
    assert args.fonts_dir == Path("../custom-fonts")
    assert args.output == Path("custom-interior.pdf")


@pytest.mark.parametrize("argument", ["-h", "--help"])
def test_parse_help(argument, capsys):
    parser = create_parser()

    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args([argument])

    assert exc_info.value.code == 0

    captured = capsys.readouterr()

    assert "usage:" in captured.out
    assert "book-builder" in captured.out
    assert "book_dir" in captured.out
    assert "--no-color" in captured.out
    assert "--fonts-dir" in captured.out
    assert "--output" in captured.out
    assert "--overwrite" in captured.out
    assert "--version" in captured.out
    assert "Examples:" in captured.out
    assert captured.err == ""


def test_parse_version(capsys):
    parser = create_parser()

    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args(["--version"])

    assert exc_info.value.code == 0

    captured = capsys.readouterr()

    assert captured.out.strip() == (f"book-builder {version('book-builder')}")
    assert captured.err == ""


def test_parse_missing_book_directory(capsys):
    parser = create_parser()

    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args([])

    assert exc_info.value.code == 2

    captured = capsys.readouterr()

    assert captured.out == ""
    assert "book_dir" in captured.err
    assert "required" in captured.err


def test_parse_unknown_argument(capsys):
    parser = create_parser()

    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args(["../Books/MyBook", "--unknown"])

    assert exc_info.value.code == 2

    captured = capsys.readouterr()

    assert "unrecognized arguments" in captured.err
    assert "--unknown" in captured.err


@pytest.mark.parametrize(
    "argument",
    ["--fonts-dir", "--output"],
)
def test_parse_missing_optional_argument_value(
    argument,
    capsys,
):
    parser = create_parser()

    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args(["../Books/MyBook", argument])

    assert exc_info.value.code == 2

    captured = capsys.readouterr()

    assert argument in captured.err
    assert "expected one argument" in captured.err


def test_resolve_paths_with_defaults(tmp_path):
    project_dir = tmp_path / "Project"
    book_dir = project_dir / "Books" / "MyBook"

    paths = resolve_paths(book_dir)

    assert paths.book_dir == book_dir.resolve()

    assert paths.fonts_dir == (project_dir.resolve() / "fonts")

    assert paths.output_path == (book_dir.resolve() / "output" / "interior.pdf")


def test_resolve_paths_returns_build_paths(tmp_path):
    paths = resolve_paths(tmp_path / "Books" / "MyBook")

    assert isinstance(paths, BuildPaths)


def test_resolve_paths_with_relative_book_directory(
    tmp_path,
    monkeypatch,
):
    project_dir = tmp_path / "Project"
    scripts_dir = project_dir / "scripts"
    scripts_dir.mkdir(parents=True)

    monkeypatch.chdir(scripts_dir)

    paths = resolve_paths(Path("../Books/MyBook"))

    assert paths.book_dir == (project_dir / "Books" / "MyBook").resolve()

    assert paths.fonts_dir == (project_dir / "fonts").resolve()

    assert (
        paths.output_path
        == (project_dir / "Books" / "MyBook" / "output" / "interior.pdf").resolve()
    )


def test_resolve_paths_with_explicit_fonts_directory(tmp_path):
    book_dir = tmp_path / "Books" / "MyBook"
    fonts_dir = tmp_path / "CustomFonts"

    paths = resolve_paths(
        book_dir=book_dir,
        fonts_dir=fonts_dir,
    )

    assert paths.fonts_dir == fonts_dir.resolve()

    assert paths.output_path == (book_dir.resolve() / "output" / "interior.pdf")


def test_resolve_paths_with_explicit_output_path(tmp_path):
    book_dir = tmp_path / "Books" / "MyBook"
    output_path = tmp_path / "Exports" / "custom.pdf"

    paths = resolve_paths(
        book_dir=book_dir,
        output_path=output_path,
    )

    assert paths.output_path == output_path.resolve()
    assert paths.fonts_dir == tmp_path.resolve() / "fonts"


def test_resolve_paths_with_all_explicit_paths(tmp_path):
    book_dir = tmp_path / "Books" / "MyBook"
    fonts_dir = tmp_path / "CustomFonts"
    output_path = tmp_path / "Exports" / "custom.pdf"

    paths = resolve_paths(
        book_dir=book_dir,
        fonts_dir=fonts_dir,
        output_path=output_path,
    )

    assert paths == BuildPaths(
        book_dir=book_dir.resolve(),
        fonts_dir=fonts_dir.resolve(),
        output_path=output_path.resolve(),
    )


def test_resolve_paths_with_relative_overrides(
    tmp_path,
    monkeypatch,
):
    project_dir = tmp_path / "Project"
    scripts_dir = project_dir / "scripts"
    scripts_dir.mkdir(parents=True)

    monkeypatch.chdir(scripts_dir)

    paths = resolve_paths(
        book_dir=Path("../Books/MyBook"),
        fonts_dir=Path("../CustomFonts"),
        output_path=Path("custom.pdf"),
    )

    assert paths.book_dir == (project_dir / "Books" / "MyBook").resolve()

    assert paths.fonts_dir == (project_dir / "CustomFonts").resolve()

    assert paths.output_path == (scripts_dir / "custom.pdf").resolve()


def test_resolve_paths_expands_home_directory(
    tmp_path,
    monkeypatch,
):
    home_dir = tmp_path / "Home"
    home_dir.mkdir()

    monkeypatch.setenv("HOME", str(home_dir))
    monkeypatch.setenv("USERPROFILE", str(home_dir))

    paths = resolve_paths(
        book_dir=Path("~/Books/MyBook"),
        fonts_dir=Path("~/CustomFonts"),
        output_path=Path("~/Exports/interior.pdf"),
    )

    assert paths.book_dir == (home_dir / "Books" / "MyBook").resolve()

    assert paths.fonts_dir == (home_dir / "CustomFonts").resolve()

    assert paths.output_path == (home_dir / "Exports" / "interior.pdf").resolve()


def test_resolve_paths_does_not_create_directories(tmp_path):
    book_dir = tmp_path / "Books" / "MyBook"

    paths = resolve_paths(book_dir)

    assert not paths.book_dir.exists()
    assert not paths.fonts_dir.exists()
    assert not paths.output_path.exists()
    assert not paths.output_path.parent.exists()


def test_build_paths_is_immutable(tmp_path):
    paths = resolve_paths(tmp_path / "Books" / "MyBook")

    with pytest.raises(FrozenInstanceError):
        paths.book_dir = tmp_path / "AnotherBook"


def test_main_with_default_paths(
    tmp_path,
    capsys,
    mock_book_workflow,
):
    book, _, mock_load, mock_validate = mock_book_workflow

    book_dir = tmp_path / "Books" / "MyBook"

    exit_code = main([str(book_dir)])

    captured = capsys.readouterr()

    assert exit_code == 0
    assert "BOOK BUILDER" in captured.out

    assert f"Book directory:  {book_dir.resolve()}" in captured.out

    assert f"Fonts directory: {tmp_path.resolve() / 'fonts'}" in captured.out

    expected_output = book_dir.resolve() / "output" / "interior.pdf"

    assert expected_output.is_file()

    assert f"Output PDF:      {expected_output}" in captured.out

    assert "The Enchanted Forest" in captured.out
    assert "[1/4] VALIDATING BOOK" in captured.out

    assert "[OK] Pre-generation validation passed." in captured.out

    assert "[OK] Temporary interior PDF saved." in captured.out
    assert "[2/4] GENERATING INTERIOR" in captured.out
    assert "[3/4] ARTWORK QUALITY REPORT" in captured.out
    assert "[4/4] VALIDATING GENERATED PDF" in captured.out

    assert "[OK] Post-generation validation passed." in captured.out

    assert "BUILD SUCCESSFUL" in captured.out

    assert captured.err == ""

    mock_load.assert_called_once_with(book_dir.resolve())

    mock_validate.assert_called_once_with(
        book=book,
        book_dir=book_dir.resolve(),
        fonts_dir=tmp_path.resolve() / "fonts",
    )


def test_main_with_explicit_paths(
    tmp_path,
    capsys,
    mock_book_workflow,
):
    book, _, mock_load, mock_validate = mock_book_workflow

    book_dir = tmp_path / "Books" / "MyBook"
    fonts_dir = tmp_path / "CustomFonts"
    output_path = tmp_path / "Exports" / "custom.pdf"

    exit_code = main(
        [
            str(book_dir),
            "--fonts-dir",
            str(fonts_dir),
            "--output",
            str(output_path),
        ]
    )

    captured = capsys.readouterr()

    assert exit_code == 0
    assert output_path.is_file()

    assert f"Book directory:  {book_dir.resolve()}" in captured.out

    assert f"Fonts directory: {fonts_dir.resolve()}" in captured.out

    assert f"Output PDF:      {output_path.resolve()}" in captured.out

    assert captured.err == ""

    mock_load.assert_called_once_with(book_dir.resolve())

    mock_validate.assert_called_once_with(
        book=book,
        book_dir=book_dir.resolve(),
        fonts_dir=fonts_dir.resolve(),
    )


def test_main_with_help(capsys):
    with pytest.raises(SystemExit) as exc_info:
        main(["--help"])

    assert exc_info.value.code == 0

    captured = capsys.readouterr()

    assert "usage:" in captured.out
    assert "BOOK BUILDER" not in captured.out


def test_main_without_arguments(capsys):
    with pytest.raises(SystemExit) as exc_info:
        main([])

    assert exc_info.value.code == 2

    captured = capsys.readouterr()

    assert captured.out == ""
    assert "required" in captured.err


def test_parse_color_enabled_by_default():
    parser = create_parser()

    args = parser.parse_args(["../Books/MyBook"])

    assert args.no_color is False


def test_parse_no_color_argument():
    parser = create_parser()

    args = parser.parse_args(["../Books/MyBook", "--no-color"])

    assert args.no_color is True


def test_main_with_validation_warning(
    tmp_path,
    capsys,
    mock_book_workflow,
):
    _, result, _, _ = mock_book_workflow

    result.add_warning("ISBN not yet assigned.")

    exit_code = main([str(tmp_path / "Books" / "MyBook")])

    captured = capsys.readouterr()

    assert exit_code == 0

    assert "[WARNING] ISBN not yet assigned." in captured.out

    assert "[OK] Pre-generation validation passed." in captured.out

    assert "Errors: 0" in captured.out
    assert "Warnings: 1" in captured.out
    assert "[OK] Temporary interior PDF saved." in captured.out
    assert "[2/4] GENERATING INTERIOR" in captured.out


def test_main_with_validation_error(
    tmp_path,
    capsys,
    mock_book_workflow,
):
    _, result, _, _ = mock_book_workflow

    result.add_error("Missing story illustration.")
    result.add_warning("ISBN not yet assigned.")

    exit_code = main([str(tmp_path / "Books" / "MyBook")])

    captured = capsys.readouterr()

    assert exit_code == 1

    assert "[ERROR] Missing story illustration." in captured.out

    assert "[ERROR] Pre-generation validation failed." in captured.out

    assert "Errors: 1" in captured.out
    assert "Warnings: 1" in captured.out

    assert "[OK] Temporary interior PDF saved." not in captured.out
    assert "[2/4] GENERATING INTERIOR" not in captured.out


@pytest.mark.parametrize(
    "exception",
    [
        FileNotFoundError("Missing metadata file."),
        PermissionError("Permission denied."),
        ValueError("Invalid book metadata."),
    ],
)
def test_main_with_book_loading_failure(
    tmp_path,
    capsys,
    mock_book_workflow,
    exception,
):
    _, _, mock_load, mock_validate = mock_book_workflow

    mock_load.side_effect = exception

    exit_code = main([str(tmp_path / "Books" / "MyBook")])

    captured = capsys.readouterr()

    assert exit_code == 1

    assert f"[ERROR] Unable to load book: {exception}" in captured.out

    assert "[1/4] VALIDATING BOOK" not in captured.out

    mock_validate.assert_not_called()


@pytest.mark.parametrize("no_color", [False, True])
def test_main_passes_color_option_to_terminal(
    tmp_path,
    monkeypatch,
    mock_book_workflow,
    no_color,
):
    mock_terminal = Mock()
    mock_terminal_class = Mock(return_value=mock_terminal)

    monkeypatch.setattr(
        "book_builder.cli.Terminal",
        mock_terminal_class,
    )

    arguments = [str(tmp_path / "Books" / "MyBook")]

    if no_color:
        arguments.append("--no-color")

    exit_code = main(arguments)

    assert exit_code == 0

    mock_terminal_class.assert_called_once_with(no_color=no_color)


def test_main_generates_pdf(
    tmp_path,
    mock_book_workflow,
):
    book_dir = tmp_path / "Books" / "MyBook"
    output_path = book_dir / "output" / "interior.pdf"

    exit_code = main([str(book_dir)])

    assert exit_code == 0
    assert output_path.is_file()

    assert output_path.read_bytes() == b"Example PDF data"


def test_parse_overwrite_disabled_by_default():
    parser = create_parser()

    args = parser.parse_args(["../Books/MyBook"])

    assert args.overwrite is False


def test_parse_overwrite_argument():
    parser = create_parser()

    args = parser.parse_args(["../Books/MyBook", "--overwrite"])

    assert args.overwrite is True


def test_main_preserves_existing_output(
    tmp_path,
    capsys,
    mock_book_workflow,
):
    book_dir = tmp_path / "Books" / "MyBook"
    output_path = book_dir / "output" / "interior.pdf"

    output_path.parent.mkdir(parents=True)
    output_path.write_bytes(b"Existing PDF data")

    exit_code = main([str(book_dir)])

    captured = capsys.readouterr()

    assert exit_code == 1

    assert "Output PDF already exists:" in captured.out
    assert "Use --overwrite" in captured.out

    assert "[2/4] GENERATING INTERIOR" not in captured.out

    assert output_path.read_bytes() == b"Existing PDF data"


def test_main_overwrites_existing_output_when_requested(
    tmp_path,
    capsys,
    mock_book_workflow,
):
    book_dir = tmp_path / "Books" / "MyBook"
    output_path = book_dir / "output" / "interior.pdf"

    output_path.parent.mkdir(parents=True)
    output_path.write_bytes(b"Existing PDF data")

    exit_code = main([str(book_dir), "--overwrite"])

    captured = capsys.readouterr()

    assert exit_code == 0
    assert "[OK] Temporary interior PDF saved." in captured.out

    assert output_path.read_bytes() == b"Example PDF data"


def test_main_rejects_non_pdf_output(
    tmp_path,
    capsys,
    mock_book_workflow,
):
    book_dir = tmp_path / "Books" / "MyBook"
    output_path = tmp_path / "metadata.txt"

    output_path.write_text("Existing metadata")

    exit_code = main(
        [
            str(book_dir),
            "--output",
            str(output_path),
            "--overwrite",
        ]
    )

    captured = capsys.readouterr()

    assert exit_code == 1

    assert "Output filename must have a .pdf extension." in captured.out

    assert output_path.read_text() == "Existing metadata"


def test_main_accepts_uppercase_pdf_extension(
    tmp_path,
    mock_book_workflow,
):
    book_dir = tmp_path / "Books" / "MyBook"
    output_path = tmp_path / "interior.PDF"

    exit_code = main(
        [
            str(book_dir),
            "--output",
            str(output_path),
        ]
    )

    assert exit_code == 0
    assert output_path.is_file()


def test_main_rendering_workflow(
    tmp_path,
    monkeypatch,
    capsys,
    mock_book_workflow,
):
    book, _, _, _ = mock_book_workflow

    book_dir = tmp_path / "Books" / "MyBook"
    output_path = book_dir / "output" / "interior.pdf"

    diagnostic = SvgDiagnostic(
        path=Path("Image01.svg"),
        page_number=3,
        placement=ImagePlacement(
            x=36,
            y=36,
            width=540,
            height=576,
        ),
        contains_image_elements=False,
    )

    def render(**kwargs):
        assert kwargs["book"] is book
        assert kwargs["book_dir"] == book_dir.resolve()

        assert kwargs["fonts_dir"] == (tmp_path.resolve() / "fonts")

        temporary_path = kwargs["output_path"]

        assert temporary_path != output_path.resolve()
        assert temporary_path.name == output_path.name
        assert temporary_path.parent.parent == output_path.parent.resolve()

        image_callback = kwargs["on_image_placed"]

        image_callback(diagnostic)

        assert image_callback.__self__ == [diagnostic]

        page_callback = kwargs["on_page_complete"]

        for page_number in range(1, 9):
            page_callback(page_number)

        temporary_path.write_bytes(b"x" * (2 * 1024**2))

        return temporary_path

    mock_render = Mock(side_effect=render)

    monkeypatch.setattr(
        "book_builder.cli.render_interior",
        mock_render,
    )

    monkeypatch.setattr(
        "book_builder.cli.perf_counter",
        Mock(side_effect=[10.0, 12.5]),
    )

    exit_code = main([str(book_dir)])

    captured = capsys.readouterr()

    assert exit_code == 0

    mock_render.assert_called_once()

    assert "Pages completed: 0/8 (0%)" in captured.out
    assert "Pages completed: 8/8 (100%)" in captured.out

    assert "All pages generated. Saving PDF..." in captured.out
    assert "[OK] Temporary interior PDF saved." in captured.out

    assert "File size:        2.00 MiB" in captured.out
    assert "Generation time:  2.50 seconds" in captured.out

    assert captured.out.index(
        "All pages generated. Saving PDF..."
    ) < captured.out.index("[OK] Temporary interior PDF saved.")


@pytest.mark.parametrize(
    "exception",
    [
        OSError("Unable to save PDF."),
        ValueError("Invalid illustration dimensions."),
    ],
)
def test_main_with_rendering_failure(
    tmp_path,
    monkeypatch,
    capsys,
    mock_book_workflow,
    exception,
):
    mock_render = Mock(side_effect=exception)

    monkeypatch.setattr(
        "book_builder.cli.render_interior",
        mock_render,
    )

    exit_code = main([str(tmp_path / "Books" / "MyBook")])

    captured = capsys.readouterr()

    assert exit_code == 1

    assert f"[ERROR] Unable to generate interior PDF: {exception}" in captured.out

    assert "[OK] Temporary interior PDF saved." not in captured.out

    mock_render.assert_called_once()


def test_main_with_failure_after_final_page(
    tmp_path,
    monkeypatch,
    capsys,
    mock_book_workflow,
):
    def render(**kwargs):
        kwargs["on_page_complete"](8)

        raise OSError("Unable to finalize PDF.")

    monkeypatch.setattr(
        "book_builder.cli.render_interior",
        render,
    )

    exit_code = main([str(tmp_path / "Books" / "MyBook")])

    captured = capsys.readouterr()

    assert exit_code == 1

    assert "All pages generated. Saving PDF..." in captured.out

    assert "Unable to finalize PDF." in captured.out

    assert "[OK] Temporary interior PDF saved." not in captured.out


def test_main_with_missing_generated_file(
    tmp_path,
    monkeypatch,
    capsys,
    mock_book_workflow,
):
    missing_path = tmp_path / "missing.pdf"

    monkeypatch.setattr(
        "book_builder.cli.render_interior",
        Mock(return_value=missing_path),
    )

    exit_code = main([str(tmp_path / "Books" / "MyBook")])

    captured = capsys.readouterr()

    assert exit_code == 1

    assert "Unable to generate interior PDF:" in captured.out
    assert "[OK] Temporary interior PDF saved." not in captured.out


def test_main_passes_artwork_diagnostics_to_validation(
    tmp_path,
    monkeypatch,
    capsys,
    mock_book_workflow,
    mock_post_validation,
):
    book, _, _, _ = mock_book_workflow
    _, mock_validate = mock_post_validation

    book_dir = tmp_path / "Books" / "MyBook"

    svg_diagnostic = SvgDiagnostic(
        path=Path("Image01.svg"),
        page_number=3,
        placement=ImagePlacement(
            x=36,
            y=36,
            width=540,
            height=576,
        ),
        contains_image_elements=False,
    )

    raster_diagnostic = ImageDiagnostic(
        path=Path("ExamplePhoto.png"),
        page_number=7,
        placement=ImagePlacement(
            x=36,
            y=36,
            width=432,
            height=216,
        ),
        pixel_width=1800,
        pixel_height=900,
        resolution=ImageResolution(
            horizontal_ppi=300.0,
            vertical_ppi=300.0,
        ),
    )

    def render(**kwargs):
        kwargs["on_image_placed"](svg_diagnostic)
        kwargs["on_image_placed"](raster_diagnostic)

        for page_number in range(1, 9):
            kwargs["on_page_complete"](page_number)

        output_path = kwargs["output_path"]

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        output_path.write_bytes(b"Example PDF data")

        return output_path

    monkeypatch.setattr(
        "book_builder.cli.render_interior",
        render,
    )

    exit_code = main([str(book_dir)])

    captured = capsys.readouterr()

    assert exit_code == 0

    mock_validate.assert_called_once()

    output_path = book_dir.resolve() / "output" / "interior.pdf"
    temporary_path = mock_validate.call_args.kwargs["pdf_path"]

    assert temporary_path != output_path
    assert temporary_path.name == output_path.name
    assert temporary_path.parent.parent == output_path.parent

    assert not temporary_path.exists()
    assert not temporary_path.parent.exists()

    assert output_path.is_file()

    mock_validate.assert_called_once_with(
        pdf_path=temporary_path,
        book=book,
        artwork_diagnostics=[
            svg_diagnostic,
            raster_diagnostic,
        ],
    )

    assert f"{'Total artwork placements:':<28}2" in captured.out

    assert "SVG artwork: 50.0%" in captured.out
    assert "Raster artwork: 50.0%" in captured.out

    assert "Page 7 - ExamplePhoto.png" in captured.out

    assert f"{'Artwork placements:':<28}2" in captured.out

    assert "BUILD SUCCESSFUL" in captured.out


def test_main_skips_post_validation_after_pre_validation_error(
    tmp_path,
    capsys,
    mock_book_workflow,
    mock_post_validation,
):
    _, pre_validation, _, _ = mock_book_workflow
    _, mock_validate = mock_post_validation

    pre_validation.add_error("Missing illustration.")

    exit_code = main([str(tmp_path / "Books" / "MyBook")])

    captured = capsys.readouterr()

    assert exit_code == 1

    mock_validate.assert_not_called()

    assert "[3/4] ARTWORK QUALITY REPORT" not in captured.out
    assert "[4/4] VALIDATING GENERATED PDF" not in captured.out
    assert "BUILD SUCCESSFUL" not in captured.out


def test_main_skips_post_validation_after_rendering_error(
    tmp_path,
    monkeypatch,
    capsys,
    mock_post_validation,
):
    _, mock_validate = mock_post_validation

    monkeypatch.setattr(
        "book_builder.cli.render_interior",
        Mock(side_effect=OSError("Unable to save PDF.")),
    )

    exit_code = main([str(tmp_path / "Books" / "MyBook")])

    captured = capsys.readouterr()

    assert exit_code == 1

    mock_validate.assert_not_called()

    assert "[3/4] ARTWORK QUALITY REPORT" not in captured.out
    assert "[4/4] VALIDATING GENERATED PDF" not in captured.out
    assert "BUILD SUCCESSFUL" not in captured.out


def test_main_reports_build_stages_in_order(
    tmp_path,
    capsys,
    mock_book_workflow,
):
    exit_code = main([str(tmp_path / "Books" / "MyBook")])

    captured = capsys.readouterr()

    assert exit_code == 0

    expected_messages = [
        "[1/4] VALIDATING BOOK",
        "[2/4] GENERATING INTERIOR",
        "[OK] Temporary interior PDF saved.",
        "[3/4] ARTWORK QUALITY REPORT",
        "[4/4] VALIDATING GENERATED PDF",
        "[OK] Post-generation validation passed.",
        "[OK] Validated interior PDF published.",
        "BUILD SUCCESSFUL",
    ]

    positions = [captured.out.index(message) for message in expected_messages]

    assert positions == sorted(positions)


def test_main_preserves_existing_pdf_after_validation_failure(
    tmp_path,
    capsys,
    mock_post_validation,
):
    result, _ = mock_post_validation

    result.add_error("Incorrect PDF page count.")

    book_dir = tmp_path / "Books" / "MyBook"
    output_path = book_dir / "output" / "interior.pdf"

    output_path.parent.mkdir(parents=True)
    output_path.write_bytes(b"Previously validated PDF")

    exit_code = main([str(book_dir), "--overwrite"])

    captured = capsys.readouterr()

    assert exit_code == 1

    assert output_path.read_bytes() == b"Previously validated PDF"

    assert "BUILD FAILED" in captured.out
    assert "The generated PDF was not published." in captured.out

    assert "[OK] Validated interior PDF published." not in captured.out

    assert not list(output_path.parent.glob(".book-builder-*"))


def test_main_preserves_existing_pdf_after_rendering_failure(
    tmp_path,
    monkeypatch,
    capsys,
    mock_book_workflow,
):
    book_dir = tmp_path / "Books" / "MyBook"
    output_path = book_dir / "output" / "interior.pdf"

    output_path.parent.mkdir(parents=True)
    output_path.write_bytes(b"Previously validated PDF")

    def failed_render(**kwargs):
        kwargs["output_path"].write_bytes(b"Partially generated PDF")

        kwargs["on_page_complete"](1)

        raise OSError("Rendering failed.")

    monkeypatch.setattr(
        "book_builder.cli.render_interior",
        failed_render,
    )

    exit_code = main([str(book_dir), "--overwrite"])

    captured = capsys.readouterr()

    assert exit_code == 1

    assert output_path.read_bytes() == b"Previously validated PDF"

    assert "[ERROR] Unable to generate interior PDF:" in captured.out

    assert not list(output_path.parent.glob(".book-builder-*"))


def test_main_validates_before_replacing_existing_pdf(
    tmp_path,
    monkeypatch,
    mock_book_workflow,
):
    book_dir = tmp_path / "Books" / "MyBook"
    output_path = book_dir / "output" / "interior.pdf"

    output_path.parent.mkdir(parents=True)
    output_path.write_bytes(b"Previously validated PDF")

    def validate(**kwargs):
        temporary_path = kwargs["pdf_path"]

        assert temporary_path != output_path.resolve()

        assert temporary_path.read_bytes() == b"Example PDF data"

        assert output_path.read_bytes() == b"Previously validated PDF"

        return ValidationResult()

    monkeypatch.setattr(
        "book_builder.cli.validate_generated_pdf",
        validate,
    )

    exit_code = main([str(book_dir), "--overwrite"])

    assert exit_code == 0

    assert output_path.read_bytes() == b"Example PDF data"

    assert not list(output_path.parent.glob(".book-builder-*"))


def test_main_handles_publication_failure(
    tmp_path,
    monkeypatch,
    capsys,
    mock_book_workflow,
):
    book_dir = tmp_path / "Books" / "MyBook"
    output_path = book_dir / "output" / "interior.pdf"

    output_path.parent.mkdir(parents=True)
    output_path.write_bytes(b"Previously validated PDF")

    monkeypatch.setattr(
        "book_builder.cli.publish_pdf",
        Mock(side_effect=PermissionError("Unable to replace destination.")),
    )

    exit_code = main([str(book_dir), "--overwrite"])

    captured = capsys.readouterr()

    assert exit_code == 1

    assert output_path.read_bytes() == b"Previously validated PDF"

    assert "[ERROR] Unable to complete PDF build:" in captured.out

    assert "BUILD SUCCESSFUL" not in captured.out

    assert not list(output_path.parent.glob(".book-builder-*"))


def test_main_removes_temporary_directory_after_success(
    tmp_path,
    mock_book_workflow,
):
    book_dir = tmp_path / "Books" / "MyBook"
    output_path = book_dir / "output" / "interior.pdf"

    exit_code = main([str(book_dir)])

    assert exit_code == 0

    assert output_path.is_file()

    assert not list(output_path.parent.glob(".book-builder-*"))


@pytest.mark.parametrize(
    ("exit_code", "expected"),
    [
        (ExitCode.SUCCESS, 0),
        (ExitCode.FAILURE, 1),
        (ExitCode.USAGE_ERROR, 2),
        (ExitCode.INTERRUPTED, 130),
    ],
)
def test_exit_code_values(exit_code, expected):
    assert isinstance(exit_code, int)
    assert exit_code == expected


@pytest.mark.parametrize(
    "exception",
    [
        OSError("Unable to access directory."),
        RuntimeError("Unable to resolve home directory."),
        ValueError("Invalid path."),
    ],
)
def test_main_handles_path_resolution_failure(
    tmp_path,
    capsys,
    monkeypatch,
    exception,
):
    monkeypatch.setattr(
        "book_builder.cli.resolve_paths",
        Mock(side_effect=exception),
    )

    exit_code = main([str(tmp_path / "Books" / "MyBook")])

    captured = capsys.readouterr()

    assert exit_code == ExitCode.FAILURE
    assert f"[ERROR] Unable to resolve build paths: {exception}" in captured.out


@pytest.mark.parametrize(
    "exception",
    [
        OSError("Unable to inspect assets."),
        ValueError("Invalid book configuration."),
    ],
)
def test_main_handles_pre_validation_exception(
    tmp_path,
    capsys,
    monkeypatch,
    mock_book_workflow,
    exception,
):
    book_dir = tmp_path / "Books" / "MyBook"

    monkeypatch.setattr(
        "book_builder.cli.validate_book",
        Mock(side_effect=exception),
    )

    mock_render = Mock()

    monkeypatch.setattr(
        "book_builder.cli.render_interior",
        mock_render,
    )

    exit_code = main([str(book_dir)])

    captured = capsys.readouterr()

    assert exit_code == ExitCode.FAILURE
    assert f"[ERROR] Unable to validate book: {exception}" in captured.out

    mock_render.assert_not_called()

    assert not (book_dir / "output").exists()


@pytest.mark.parametrize(
    "exception",
    [
        OSError("Unable to read generated PDF."),
        ValueError("Invalid PDF structure."),
    ],
)
def test_main_handles_post_validation_exception(
    tmp_path,
    capsys,
    monkeypatch,
    mock_book_workflow,
    exception,
):
    book_dir = tmp_path / "Books" / "MyBook"
    output_path = book_dir / "output" / "interior.pdf"

    output_path.parent.mkdir(parents=True)
    output_path.write_bytes(b"Original PDF data")

    monkeypatch.setattr(
        "book_builder.cli.validate_generated_pdf",
        Mock(side_effect=exception),
    )

    exit_code = main([str(book_dir), "--overwrite"])

    captured = capsys.readouterr()

    assert exit_code == ExitCode.FAILURE

    assert f"[ERROR] Unable to validate generated PDF: {exception}" in captured.out

    assert output_path.read_bytes() == b"Original PDF data"
    assert not list(output_path.parent.glob(".book-builder-*"))
    assert "BUILD SUCCESSFUL" not in captured.out


@pytest.mark.parametrize(
    "target",
    [
        "resolve_paths",
        "load_book",
        "validate_book",
        "render_interior",
        "validate_generated_pdf",
        "publish_pdf",
    ],
)
def test_main_handles_keyboard_interrupt(
    tmp_path,
    capsys,
    monkeypatch,
    mock_book_workflow,
    target,
):
    book_dir = tmp_path / "Books" / "MyBook"
    output_path = book_dir / "output" / "interior.pdf"

    output_path.parent.mkdir(parents=True)
    output_path.write_bytes(b"Original PDF data")

    monkeypatch.setattr(
        f"book_builder.cli.{target}",
        Mock(side_effect=KeyboardInterrupt),
    )

    exit_code = main([str(book_dir), "--overwrite"])

    captured = capsys.readouterr()

    assert exit_code == ExitCode.INTERRUPTED
    assert "[WARNING] Build interrupted by user." in captured.out
    assert "BUILD SUCCESSFUL" not in captured.out

    assert output_path.read_bytes() == b"Original PDF data"
    assert not list(output_path.parent.glob(".book-builder-*"))


def test_main_cleans_up_after_partial_render_interrupt(
    tmp_path,
    capsys,
    monkeypatch,
    mock_book_workflow,
):
    book_dir = tmp_path / "Books" / "MyBook"
    output_path = book_dir / "output" / "interior.pdf"

    def interrupted_render(**kwargs):
        temporary_path = kwargs["output_path"]

        temporary_path.write_bytes(b"Partial PDF data")
        kwargs["on_page_complete"](1)

        raise KeyboardInterrupt

    monkeypatch.setattr(
        "book_builder.cli.render_interior",
        interrupted_render,
    )

    exit_code = main([str(book_dir)])

    captured = capsys.readouterr()

    assert exit_code == ExitCode.INTERRUPTED
    assert "[WARNING] Build interrupted by user." in captured.out

    assert not output_path.exists()
    assert not list(output_path.parent.glob(".book-builder-*"))


def test_main_does_not_suppress_unexpected_exceptions(
    tmp_path,
    monkeypatch,
    mock_book_workflow,
):
    book_dir = tmp_path / "Books" / "MyBook"
    output_path = book_dir / "output" / "interior.pdf"

    monkeypatch.setattr(
        "book_builder.cli.render_interior",
        Mock(side_effect=TypeError("Unexpected programming error.")),
    )

    with pytest.raises(
        TypeError,
        match="Unexpected programming error.",
    ):
        main([str(book_dir)])

    assert not output_path.exists()
    assert not list(output_path.parent.glob(".book-builder-*"))
