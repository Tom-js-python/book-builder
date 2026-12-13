from dataclasses import FrozenInstanceError
from importlib.metadata import version
from pathlib import Path

import pytest

from book_builder.cli import (
    BuildPaths,
    create_parser,
    main,
    resolve_paths,
)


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
    assert "--fonts-dir" in captured.out
    assert "--output" in captured.out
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


def test_main_with_default_paths(tmp_path, capsys):
    book_dir = tmp_path / "Books" / "MyBook"

    main([str(book_dir)])

    captured = capsys.readouterr()

    assert "BOOK BUILDER" in captured.out

    assert f"Book directory:  {book_dir.resolve()}" in captured.out

    assert f"Fonts directory: {tmp_path.resolve() / 'fonts'}" in captured.out

    expected_output = book_dir.resolve() / "output" / "interior.pdf"

    assert f"Output PDF:      {expected_output}" in captured.out

    assert captured.err == ""


def test_main_with_explicit_paths(tmp_path, capsys):
    book_dir = tmp_path / "Books" / "MyBook"
    fonts_dir = tmp_path / "CustomFonts"
    output_path = tmp_path / "Exports" / "custom.pdf"

    main(
        [
            str(book_dir),
            "--fonts-dir",
            str(fonts_dir),
            "--output",
            str(output_path),
        ]
    )

    captured = capsys.readouterr()

    assert f"Book directory:  {book_dir.resolve()}" in captured.out

    assert f"Fonts directory: {fonts_dir.resolve()}" in captured.out

    assert f"Output PDF:      {output_path.resolve()}" in captured.out

    assert captured.err == ""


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
