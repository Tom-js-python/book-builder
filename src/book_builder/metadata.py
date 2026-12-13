import re
from pathlib import Path
from typing import Any

from book_builder.models import BookMetadata


def normalize_key(key: str) -> str:
    """Convert a human-readable metadata key to snake_case."""
    return re.sub(r"[\s-]+", "_", key.strip().lower())


def parse_key_value_pairs(text: str) -> dict[str, str]:
    """Parse colon-separated metadata into a dictionary."""
    data: dict[str, str] = {}

    for line_number, line in enumerate(text.splitlines(), start=1):
        line = line.strip()

        if not line or line.startswith("#"):
            continue

        if ":" not in line:
            raise ValueError(
                f"Invalid metadata on line {line_number}: expected a key-value pair."
            )

        key, value = line.split(":", maxsplit=1)
        key = normalize_key(key)

        if not key:
            raise ValueError(f"Empty metadata key on line {line_number}.")

        if key in data:
            raise ValueError(f"Duplicate metadata key on line {line_number}: {key}")

        data[key] = value.strip()

    return data


def parse_trim_size(value: str) -> dict[str, float]:
    """Parse a trim size expressed in inches."""
    match = re.fullmatch(
        r"(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)\s*inches",
        value,
        flags=re.IGNORECASE,
    )

    if match is None:
        raise ValueError(f"Invalid trim size: {value}")

    return {
        "width": float(match.group(1)),
        "height": float(match.group(2)),
    }


def parse_age_range(value: str) -> dict[str, int]:
    """Parse an age range separated by a hyphen or dash."""
    match = re.fullmatch(r"(\d+)\s*[-–—]\s*(\d+)", value)

    if match is None:
        raise ValueError(f"Invalid age range: {value}")

    return {
        "minimum": int(match.group(1)),
        "maximum": int(match.group(2)),
    }


def parse_measurement(value: str, unit: str) -> float:
    """Parse a numeric measurement with an expected unit."""
    match = re.fullmatch(
        rf"(\d+(?:\.\d+)?)\s*{re.escape(unit)}",
        value,
        flags=re.IGNORECASE,
    )

    if match is None:
        raise ValueError(f"Invalid measurement: {value}. Expected unit: {unit}.")

    return float(match.group(1))


def parse_boolean(value: str) -> bool:
    """Parse a human-readable boolean value."""
    normalized = value.strip().lower()

    if normalized in {"yes", "true"}:
        return True

    if normalized in {"no", "false"}:
        return False

    raise ValueError(f"Invalid boolean value: {value}")


def parse_bleed(value: str) -> bool:
    """Parse the printing bleed setting."""
    normalized = value.strip().lower()

    if normalized == "bleed":
        return True

    if normalized == "no bleed":
        return False

    raise ValueError(f"Invalid bleed setting: {value}")


def parse_page_numbers(value: str) -> bool:
    """Parse the page numbering setting."""
    if value.strip().lower() == "none":
        return False

    return parse_boolean(value)


def convert_metadata(raw_data: dict[str, str]) -> dict[str, Any]:
    """Convert human-readable metadata into structured values."""
    data: dict[str, Any] = dict(raw_data)

    converters = {
        "trim_size": parse_trim_size,
        "target_age": parse_age_range,
        "story_font_size": lambda value: parse_measurement(value, "pt"),
        "margins": lambda value: parse_measurement(value, "inches"),
        "bleed": parse_bleed,
        "page_numbers": parse_page_numbers,
        "illustration_format": str.lower,
        "ai_generated_text": parse_boolean,
        "ai_generated_illustrations": parse_boolean,
        "photo_brightness": float,
        "photo_contrast": float,
    }

    for key, converter in converters.items():
        if key in raw_data:
            data[key] = converter(raw_data[key])

    optional_fields = {
        "series_title",
        "series_number",
        "subtitle",
        "isbn",
        "title_illustration",
        "meet_the_cats_photo",
        "photo_caption",
        "title_page_title",
    }

    for key in optional_fields:
        if key in raw_data:
            if raw_data[key].lower() in {"", "none", "tbd"}:
                data[key] = None

    return data


def load_metadata(path: Path) -> BookMetadata:
    """Read, parse and validate a book's metadata file."""
    text = path.read_text(encoding="utf-8-sig")
    raw_data = parse_key_value_pairs(text)
    converted_data = convert_metadata(raw_data)

    return BookMetadata.model_validate(converted_data)
