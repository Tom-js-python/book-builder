from pathlib import Path
from shutil import copyfile

import pytest
import reportlab
from pypdf import PdfReader

from book_builder.cli import ExitCode, main


@pytest.fixture
def integration_book(tmp_path):
    """Create a complete fictional book with real test assets."""
    fixtures_dir = Path(__file__).parent / "fixtures"

    book_dir = tmp_path / "Books" / "TheEnchantedForest"
    fonts_dir = tmp_path / "fonts"

    metadata_dir = book_dir / "metadata"
    manuscript_dir = book_dir / "manuscript"
    frontmatter_dir = book_dir / "frontmatter"
    illustrations_dir = book_dir / "illustrations_vector"

    for directory in (
        metadata_dir,
        manuscript_dir,
        frontmatter_dir,
        illustrations_dir,
    ):
        directory.mkdir(parents=True)

    metadata_text = (fixtures_dir / "metadata.txt").read_text(
        encoding="utf-8",
    )

    metadata_text = metadata_text.replace(
        "Story Page Count: 20",
        "Story Page Count: 3",
    )

    metadata_text = metadata_text.replace(
        "Total Page Count: 46",
        "Total Page Count: 8",
    )

    metadata_text = metadata_text.replace(
        "Title Illustration: TitleIllustration.png",
        "Title Illustration: TitleIllustration.svg",
    )

    metadata_text = metadata_text.replace(
        "ISBN: TBD",
        "ISBN: 9781234567897",
    )

    metadata_text += (
        "\nIllustration Directory: illustrations_vector\nIllustration Format: SVG\n"
    )

    (metadata_dir / "metadata.txt").write_text(
        metadata_text,
        encoding="utf-8",
    )

    copyfile(
        fixtures_dir / "story.txt",
        manuscript_dir / "story.txt",
    )

    copyfile(
        fixtures_dir / "copyright.txt",
        frontmatter_dir / "copyright.txt",
    )

    svg_content = """
<svg xmlns="http://www.w3.org/2000/svg"
     width="200pt"
     height="300pt"
     viewBox="0 0 200 300">
    <rect x="10" y="10" width="180" height="280"
          fill="none" stroke="black" stroke-width="2"/>
    <circle cx="100" cy="150" r="50"
            fill="none" stroke="black" stroke-width="2"/>
</svg>
""".strip()

    (frontmatter_dir / "TitleIllustration.svg").write_text(
        svg_content,
        encoding="utf-8",
    )

    for page_number in range(1, 4):
        illustration_path = illustrations_dir / f"Image{page_number:02d}.svg"

        illustration_path.write_text(
            svg_content,
            encoding="utf-8",
        )

    reportlab_fonts_dir = Path(reportlab.__file__).resolve().parent / "fonts"

    family_dir = fonts_dir / "Nunito"
    family_dir.mkdir(parents=True)

    font_mapping = {
        "Regular": "Vera.ttf",
        "SemiBold": "VeraBd.ttf",
        "Bold": "VeraBd.ttf",
        "ExtraBold": "VeraBd.ttf",
        "Italic": "VeraIt.ttf",
        "BoldItalic": "VeraBI.ttf",
    }

    for variant, source_filename in font_mapping.items():
        copyfile(
            reportlab_fonts_dir / source_filename,
            family_dir / f"Nunito-{variant}.ttf",
        )

    return book_dir


def test_cli_generates_valid_interior(
    integration_book,
    capsys,
):
    exit_code = main(
        [
            str(integration_book),
            "--no-color",
        ],
    )

    captured = capsys.readouterr()

    output_path = integration_book / "output" / "interior.pdf"

    assert exit_code == ExitCode.SUCCESS
    assert output_path.is_file()
    assert output_path.stat().st_size > 0

    assert "[OK] Pre-generation validation passed." in captured.out
    assert "[OK] Post-generation validation passed." in captured.out
    assert "[OK] Validated interior PDF published." in captured.out
    assert "BUILD SUCCESSFUL" in captured.out
    assert "[OK] Build completed without warnings." in captured.out

    reader = PdfReader(output_path)

    assert len(reader.pages) == 8
    assert reader.metadata.title == "The Enchanted Forest"
    assert reader.metadata.author == "Example Author"

    for page in reader.pages:
        assert float(page.mediabox.width) == 612
        assert float(page.mediabox.height) == 792

    title_text = " ".join(
        reader.pages[0].extract_text().split(),
    )

    assert "The Enchanted Forest" in title_text

    for page_index in (3, 5, 7):
        assert not reader.pages[page_index].extract_text().strip()

    assert not list(output_path.parent.glob(".book-builder-*"))


def test_cli_protects_existing_pdf(
    integration_book,
    capsys,
):
    assert main([str(integration_book)]) == ExitCode.SUCCESS

    output_path = integration_book / "output" / "interior.pdf"
    original_pdf = output_path.read_bytes()

    capsys.readouterr()

    exit_code = main([str(integration_book)])

    captured = capsys.readouterr()

    assert exit_code == ExitCode.FAILURE
    assert "[ERROR] Output PDF already exists:" in captured.out
    assert "Use --overwrite" in captured.out

    assert output_path.read_bytes() == original_pdf
    assert not list(output_path.parent.glob(".book-builder-*"))


def test_cli_replaces_existing_pdf(
    integration_book,
    capsys,
):
    assert main([str(integration_book)]) == ExitCode.SUCCESS

    output_path = integration_book / "output" / "interior.pdf"
    original_pdf = output_path.read_bytes()

    metadata_path = integration_book / "metadata" / "metadata.txt"

    metadata_text = metadata_path.read_text(
        encoding="utf-8",
    )

    metadata_text = metadata_text.replace(
        "Author: Example Author",
        "Author: Revised Author",
    )

    metadata_path.write_text(
        metadata_text,
        encoding="utf-8",
    )

    capsys.readouterr()

    exit_code = main(
        [
            str(integration_book),
            "--overwrite",
        ],
    )

    captured = capsys.readouterr()

    assert exit_code == ExitCode.SUCCESS
    assert output_path.read_bytes() != original_pdf

    reader = PdfReader(output_path)

    assert len(reader.pages) == 8
    assert reader.metadata.author == "Revised Author"

    assert "BUILD SUCCESSFUL" in captured.out
    assert not list(output_path.parent.glob(".book-builder-*"))


def test_cli_rejects_missing_illustration(
    integration_book,
    capsys,
):
    missing_illustration = integration_book / "illustrations_vector" / "Image02.svg"

    missing_illustration.unlink()

    exit_code = main([str(integration_book)])

    captured = capsys.readouterr()

    output_path = integration_book / "output" / "interior.pdf"

    assert exit_code == ExitCode.FAILURE
    assert "[ERROR] Pre-generation validation failed." in captured.out
    assert "Image02.svg" in captured.out

    assert not output_path.exists()
    assert not output_path.parent.exists()


def test_cli_preserves_pdf_after_invalid_svg(
    integration_book,
    capsys,
):
    assert main([str(integration_book)]) == ExitCode.SUCCESS

    output_path = integration_book / "output" / "interior.pdf"
    original_pdf = output_path.read_bytes()

    illustration_path = integration_book / "illustrations_vector" / "Image02.svg"

    illustration_path.write_text(
        "This is not a valid SVG document.",
        encoding="utf-8",
    )

    capsys.readouterr()

    exit_code = main(
        [
            str(integration_book),
            "--overwrite",
        ],
    )

    captured = capsys.readouterr()

    assert exit_code == ExitCode.FAILURE
    assert "[ERROR] Unable to generate interior PDF:" in captured.out
    assert "BUILD SUCCESSFUL" not in captured.out

    assert output_path.read_bytes() == original_pdf
    assert not list(output_path.parent.glob(".book-builder-*"))
