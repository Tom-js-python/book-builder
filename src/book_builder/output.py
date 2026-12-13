from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory


@contextmanager
def temporary_pdf_path(output_path: Path) -> Iterator[Path]:
    """Provide a temporary PDF path on the destination filesystem."""
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with TemporaryDirectory(
        prefix=".book-builder-",
        dir=output_path.parent,
    ) as temporary_directory:
        yield Path(temporary_directory) / output_path.name


def publish_pdf(
    temporary_path: Path,
    output_path: Path,
    *,
    overwrite: bool = False,
) -> None:
    """Atomically publish a generated PDF."""
    if overwrite:
        temporary_path.replace(output_path)
    else:
        output_path.hardlink_to(temporary_path)
