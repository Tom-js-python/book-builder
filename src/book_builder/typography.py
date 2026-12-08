from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

FONT_VARIANTS = (
    "Regular",
    "SemiBold",
    "Bold",
    "ExtraBold",
    "Italic",
    "BoldItalic",
)


def register_fonts(fonts_dir: Path, font_family: str) -> None:
    """Register a font family and its variants with ReportLab."""
    family_dir = fonts_dir / font_family

    for variant in FONT_VARIANTS:
        font_name = f"{font_family}-{variant}"
        font_path = family_dir / f"{font_name}.ttf"

        if not font_path.is_file():
            raise FileNotFoundError(f"Font file not found: {font_path}")

        pdfmetrics.registerFont(TTFont(font_name, str(font_path)))

    pdfmetrics.registerFontFamily(
        font_family,
        normal=f"{font_family}-Regular",
        bold=f"{font_family}-Bold",
        italic=f"{font_family}-Italic",
        boldItalic=f"{font_family}-BoldItalic",
    )
