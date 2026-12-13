import pytest

from book_builder.output import publish_pdf, temporary_pdf_path


def test_temporary_pdf_path_creates_parent_directory(tmp_path):
    output_path = tmp_path / "Exports" / "interior.pdf"

    assert not output_path.parent.exists()

    with temporary_pdf_path(output_path) as temporary_path:
        assert output_path.parent.is_dir()
        assert temporary_path.parent.is_dir()
        assert temporary_path.parent.parent == output_path.parent
        assert temporary_path.name == output_path.name
        assert temporary_path != output_path


def test_temporary_pdf_path_cleans_up_after_success(tmp_path):
    output_path = tmp_path / "interior.pdf"

    with temporary_pdf_path(output_path) as temporary_path:
        temporary_directory = temporary_path.parent

        temporary_path.write_bytes(b"Temporary PDF data")

        assert temporary_path.is_file()

    assert not temporary_path.exists()
    assert not temporary_directory.exists()
    assert not output_path.exists()


def test_temporary_pdf_path_cleans_up_after_exception(tmp_path):
    output_path = tmp_path / "interior.pdf"

    with pytest.raises(ValueError, match="Rendering failed"):
        with temporary_pdf_path(output_path) as temporary_path:
            temporary_directory = temporary_path.parent

            temporary_path.write_bytes(b"Partial PDF data")

            raise ValueError("Rendering failed")

    assert not temporary_directory.exists()
    assert not output_path.exists()


def test_temporary_pdf_path_cleans_up_after_interrupt(tmp_path):
    output_path = tmp_path / "interior.pdf"

    with pytest.raises(KeyboardInterrupt):
        with temporary_pdf_path(output_path) as temporary_path:
            temporary_directory = temporary_path.parent

            temporary_path.write_bytes(b"Partial PDF data")

            raise KeyboardInterrupt

    assert not temporary_directory.exists()
    assert not output_path.exists()


def test_temporary_pdf_paths_are_unique(tmp_path):
    output_path = tmp_path / "interior.pdf"

    with (
        temporary_pdf_path(output_path) as first,
        temporary_pdf_path(output_path) as second,
    ):
        assert first != second
        assert first.parent != second.parent


@pytest.mark.parametrize("overwrite", [False, True])
def test_publish_pdf_to_new_destination(tmp_path, overwrite):
    output_path = tmp_path / "interior.pdf"

    with temporary_pdf_path(output_path) as temporary_path:
        temporary_path.write_bytes(b"New PDF data")

        publish_pdf(
            temporary_path,
            output_path,
            overwrite=overwrite,
        )

    assert output_path.read_bytes() == b"New PDF data"


def test_publish_pdf_replaces_existing_destination(tmp_path):
    output_path = tmp_path / "interior.pdf"
    output_path.write_bytes(b"Original PDF data")

    with temporary_pdf_path(output_path) as temporary_path:
        temporary_path.write_bytes(b"New PDF data")

        publish_pdf(
            temporary_path,
            output_path,
            overwrite=True,
        )

        assert not temporary_path.exists()

    assert output_path.read_bytes() == b"New PDF data"


def test_publish_pdf_preserves_existing_destination(tmp_path):
    output_path = tmp_path / "interior.pdf"
    output_path.write_bytes(b"Original PDF data")

    with temporary_pdf_path(output_path) as temporary_path:
        temporary_path.write_bytes(b"New PDF data")

        with pytest.raises(FileExistsError):
            publish_pdf(
                temporary_path,
                output_path,
            )

        assert temporary_path.read_bytes() == b"New PDF data"

    assert output_path.read_bytes() == b"Original PDF data"


@pytest.mark.parametrize("overwrite", [False, True])
def test_publish_pdf_with_missing_source(tmp_path, overwrite):
    output_path = tmp_path / "interior.pdf"
    temporary_path = tmp_path / "missing.pdf"

    with pytest.raises(FileNotFoundError):
        publish_pdf(
            temporary_path,
            output_path,
            overwrite=overwrite,
        )

    assert not output_path.exists()
