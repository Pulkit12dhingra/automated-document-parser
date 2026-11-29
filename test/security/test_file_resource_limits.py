"""Security tests for file-size and DOCX archive preflight limits."""

import zipfile

import pytest

from automated_document_parser import DocumentProcessor, FileResourceLimits
from automated_document_parser.loaders import FileLoader


def _write_docx_zip(path, members):
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in members:
            archive.writestr(name, content)


def _write_duplicate_docx(path):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", "one")
        archive.writestr("word/document.xml", "two")


def test_default_file_size_limit_rejects_oversized_text_before_parsing(tmp_path):
    source = tmp_path / "large.txt"
    source.write_text("0123456789", encoding="utf-8")
    limits = FileResourceLimits(max_file_size_bytes=5)

    with pytest.raises(ValueError, match="max_file_size_bytes"):
        FileLoader(source, resource_limits=limits).load()


def test_resource_limits_can_be_disabled_explicitly(tmp_path):
    source = tmp_path / "unlimited.txt"
    source.write_text("This file exceeds a tiny custom cap.", encoding="utf-8")
    documents = FileLoader(
        source,
        resource_limits=None,
    ).load()
    assert "tiny custom cap" in documents[0].page_content


def test_docx_compression_ratio_limit_rejects_zip_bomb_shape(tmp_path):
    source = tmp_path / "ratio.docx"
    _write_docx_zip(source, [("word/document.xml", "A" * 100_000)])
    limits = FileResourceLimits(
        max_file_size_bytes=2_000_000,
        max_docx_compression_ratio=10,
    )

    with pytest.raises(ValueError, match="max_docx_compression_ratio"):
        FileLoader(source, resource_limits=limits).load()


def test_docx_uncompressed_size_limit(tmp_path):
    source = tmp_path / "uncompressed.docx"
    _write_docx_zip(source, [("word/document.xml", "document" * 100)])
    limits = FileResourceLimits(
        max_file_size_bytes=2_000_000,
        max_docx_compression_ratio=None,
        max_docx_uncompressed_bytes=100,
    )

    with pytest.raises(ValueError, match="max_docx_uncompressed_bytes"):
        FileLoader(source, resource_limits=limits).load()


def test_docx_member_count_limit(tmp_path):
    source = tmp_path / "members.docx"
    _write_docx_zip(source, [("word/a.xml", "a"), ("word/b.xml", "b")])
    limits = FileResourceLimits(
        max_file_size_bytes=2_000_000,
        max_docx_compression_ratio=None,
        max_docx_members=1,
    )

    with pytest.raises(ValueError, match="max_docx_members"):
        FileLoader(source, resource_limits=limits).load()


def test_docx_rejects_unsafe_and_duplicate_archive_paths(tmp_path):
    unsafe = tmp_path / "unsafe.docx"
    _write_docx_zip(unsafe, [("../outside.txt", "bad")])
    with pytest.raises(ValueError, match="unsafe member path"):
        FileLoader(unsafe).load()

    duplicate = tmp_path / "duplicate.docx"
    with pytest.warns(UserWarning, match="Duplicate name"):
        _write_duplicate_docx(duplicate)
    with pytest.raises(ValueError, match="duplicate member paths"):
        FileLoader(duplicate).load()


def test_docx_rejects_invalid_zip_container(tmp_path):
    source = tmp_path / "not-a-docx.docx"
    source.write_text("not a zip archive", encoding="utf-8")
    with pytest.raises(ValueError, match="not a valid ZIP"):
        FileLoader(source).load()


def test_document_processor_passes_resource_limits_to_file_loader(tmp_path):
    source = tmp_path / "processor.txt"
    source.write_text("processor limit", encoding="utf-8")
    processor = DocumentProcessor()

    with pytest.raises(ValueError, match="max_file_size_bytes"):
        processor.process(
            source,
            resource_limits=FileResourceLimits(max_file_size_bytes=3),
        )


def test_resource_limits_validate_configuration():
    with pytest.raises(ValueError, match="max_file_size_bytes"):
        FileResourceLimits(max_file_size_bytes=0)
    with pytest.raises(ValueError, match="max_docx_members"):
        FileResourceLimits(max_docx_members=-1)
    with pytest.raises(ValueError, match="compression_ratio"):
        FileResourceLimits(max_docx_compression_ratio=float("inf"))
