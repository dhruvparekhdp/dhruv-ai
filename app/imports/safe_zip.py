"""Inspect an uploaded archive before any member is read into memory."""

from __future__ import annotations

import zipfile
from pathlib import Path


class ArchiveError(ValueError):
    """The archive is not safe to open."""


def inspect_zip(path: Path, *, max_files: int = 50, max_bytes: int = 8_000_000) -> list[str]:
    """Return member names, or refuse traversal, absolute paths, and oversized archives."""
    if not zipfile.is_zipfile(path):
        raise ArchiveError("not a zip archive")
    names: list[str] = []
    total = 0
    with zipfile.ZipFile(path) as archive:
        for info in archive.infolist():
            name = info.filename
            if name.startswith("/") or ".." in Path(name).parts or "\\" in name:
                raise ArchiveError("archive member path is not allowed")
            total += info.file_size
            names.append(name)
            if len(names) > max_files or total > max_bytes:
                raise ArchiveError("archive is larger than the import limit")
    return names
