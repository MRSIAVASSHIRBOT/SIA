from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from el_agent import operations


def test_read_text_file_returns_bounded_utf8_content(tmp_path: Path):
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "note.txt").write_text("سلام، SIA", encoding="utf-8")

    result = operations.read_text_file(root, "note.txt")

    assert result == {
        "path": "note.txt",
        "content": "سلام، SIA",
        "size_bytes": len("سلام، SIA".encode("utf-8")),
    }


def test_read_text_file_accepts_exact_byte_limit(tmp_path: Path):
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "limit.txt").write_bytes(b"x" * operations.MAX_TEXT_BYTES)

    result = operations.read_text_file(root, "limit.txt")

    assert result["size_bytes"] == operations.MAX_TEXT_BYTES
    assert len(result["content"]) == operations.MAX_TEXT_BYTES


def test_read_text_file_rejects_symlink_targets(tmp_path: Path):
    root = tmp_path / "workspace"
    root.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("outside workspace", encoding="utf-8")
    link = root / "linked.txt"
    try:
        os.symlink(outside, link)
    except OSError:
        pytest.skip("symlink creation is not available on this runner")

    with pytest.raises(operations.OperationError, match="Symbolic links|regular, non-linked"):
        operations.read_text_file(root, "linked.txt")


def test_read_text_file_rejects_oversized_file_before_reading(tmp_path: Path):
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "large.txt").write_bytes(b"x" * (operations.MAX_TEXT_BYTES + 1))

    with pytest.raises(operations.OperationError, match="1 MB limit"):
        operations.read_text_file(root, "large.txt")


def test_read_text_file_enforces_stream_limit_even_if_open_metadata_underreports(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "large.txt").write_bytes(b"x" * (operations.MAX_TEXT_BYTES + 1))
    real_fstat = os.fstat

    def underreport_size(descriptor: int):
        metadata = real_fstat(descriptor)
        return SimpleNamespace(
            st_mode=metadata.st_mode,
            st_dev=metadata.st_dev,
            st_ino=metadata.st_ino,
            st_size=0,
            st_nlink=metadata.st_nlink,
            st_mtime_ns=metadata.st_mtime_ns,
            st_ctime_ns=metadata.st_ctime_ns,
        )

    monkeypatch.setattr(operations.os, "fstat", underreport_size)

    with pytest.raises(operations.OperationError, match="1 MB limit"):
        operations.read_text_file(root, "large.txt")


def test_read_text_file_rejects_path_replacement_during_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    root = tmp_path / "workspace"
    root.mkdir()
    target = root / "note.txt"
    target.write_text("original content", encoding="utf-8")
    real_read = os.read
    replaced = False

    def replace_contents_after_opened_file_is_read(descriptor: int, count: int) -> bytes:
        nonlocal replaced
        data = real_read(descriptor, count)
        if not replaced:
            replaced = True
            target.write_text("replacement content with a different size", encoding="utf-8")
        return data

    monkeypatch.setattr(operations.os, "read", replace_contents_after_opened_file_is_read)

    with pytest.raises(operations.OperationError, match="changed while being read"):
        operations.read_text_file(root, "note.txt")


def test_read_text_file_rejects_hard_linked_targets(tmp_path: Path):
    root = tmp_path / "workspace"
    root.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("outside workspace", encoding="utf-8")
    linked = root / "linked.txt"
    try:
        os.link(outside, linked)
    except OSError:
        pytest.skip("hard-link creation is not available on this runner")

    with pytest.raises(operations.OperationError, match="regular, non-linked"):
        operations.read_text_file(root, "linked.txt")


def test_read_text_file_rejects_non_utf8_content(tmp_path: Path):
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "invalid.txt").write_bytes(b"\xff\xfe\xfd")

    with pytest.raises(operations.OperationError, match="UTF-8"):
        operations.read_text_file(root, "invalid.txt")


def test_read_text_file_rejects_missing_files(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="Workspace file not found"):
        operations.read_text_file(tmp_path / "workspace", "missing.txt")
