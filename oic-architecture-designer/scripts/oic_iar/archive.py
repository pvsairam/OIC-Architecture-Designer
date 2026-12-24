"""Hardened, read-only access to an .iar (zip) archive.

Nothing is ever extracted to disk: entries are read into memory, only if they
match an allow-list, and only after path / size / ratio / link checks.
"""
from __future__ import annotations

import hashlib
import posixpath
import re
import stat
import zipfile
from dataclasses import dataclass, field


class ArchiveError(Exception):
    """The archive is malformed or violates a safety limit."""


@dataclass(frozen=True)
class Limits:
    max_entries: int = 5000
    max_entry_bytes: int = 64 * 1024 * 1024          # per file, uncompressed
    max_total_bytes: int = 256 * 1024 * 1024         # whole archive, uncompressed
    max_ratio: int = 200                             # uncompressed / compressed, per entry
    max_archive_bytes: int = 256 * 1024 * 1024       # file on disk
    max_xml_bytes: int = 32 * 1024 * 1024


_BAD_NAME = re.compile(r"[\x00-\x1f]")
_DRIVE = re.compile(r"^[A-Za-z]:")


def normalize_name(name: str) -> str:
    """Return a safe, normalised posix path or raise ArchiveError."""
    if _BAD_NAME.search(name):
        raise ArchiveError(f"control character in entry name: {name!r}")
    n = name.replace("\\", "/")
    if n.startswith("/") or _DRIVE.match(n):
        raise ArchiveError(f"absolute path in archive: {name!r}")
    parts = n.split("/")
    if any(p == ".." for p in parts):
        raise ArchiveError(f"path traversal in archive: {name!r}")
    norm = posixpath.normpath(n)
    if norm.startswith("../") or norm == "..":
        raise ArchiveError(f"path traversal in archive: {name!r}")
    return norm


@dataclass
class IarArchive:
    path: str
    sha256: str
    names: list[str]
    _zip: zipfile.ZipFile = field(repr=False)
    _infos: dict = field(repr=False)
    limits: Limits = field(default_factory=Limits)

    def has(self, name: str) -> bool:
        return name in self._infos

    def read(self, name: str, max_bytes: int | None = None) -> bytes:
        info = self._infos.get(name)
        if info is None:
            raise ArchiveError(f"entry not found: {name}")
        cap = min(max_bytes or self.limits.max_entry_bytes, self.limits.max_entry_bytes)
        if info.file_size > cap:
            raise ArchiveError(f"entry too large ({info.file_size} bytes): {name}")
        # Read at most cap+1 bytes so a lying header cannot exhaust memory.
        with self._zip.open(info) as fh:
            data = fh.read(cap + 1)
        if len(data) > cap:
            raise ArchiveError(f"entry exceeds declared size: {name}")
        return data

    def close(self) -> None:
        self._zip.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def open_archive(path: str, limits: Limits | None = None) -> IarArchive:
    limits = limits or Limits()
    import os
    try:
        size = os.path.getsize(path)
    except OSError as e:
        raise ArchiveError(f"cannot read archive: {e}") from e
    if size > limits.max_archive_bytes:
        raise ArchiveError(f"archive too large ({size} bytes)")
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    try:
        zf = zipfile.ZipFile(path)
    except zipfile.BadZipFile as e:
        raise ArchiveError(f"not a valid zip/IAR archive: {e}") from e

    infos = zf.infolist()
    if len(infos) > limits.max_entries:
        zf.close()
        raise ArchiveError(f"too many entries ({len(infos)})")
    table: dict[str, zipfile.ZipInfo] = {}
    total = 0
    try:
        for info in infos:
            name = normalize_name(info.filename)
            if info.is_dir():
                continue
            if info.flag_bits & 0x1:
                raise ArchiveError(f"encrypted entry not supported: {name}")
            mode = info.external_attr >> 16
            if mode and stat.S_ISLNK(mode):
                raise ArchiveError(f"symbolic link in archive: {name}")
            if name in table:
                raise ArchiveError(f"duplicate entry name: {name}")
            if info.file_size > limits.max_entry_bytes:
                raise ArchiveError(f"entry too large ({info.file_size} bytes): {name}")
            comp = max(info.compress_size, 1)
            if info.file_size > 1024 * 1024 and info.file_size / comp > limits.max_ratio:
                raise ArchiveError(f"suspicious compression ratio: {name}")
            total += info.file_size
            if total > limits.max_total_bytes:
                raise ArchiveError("archive expands beyond the total size limit")
            table[name] = info
    except Exception:
        zf.close()
        raise
    return IarArchive(path=path, sha256=h.hexdigest(), names=sorted(table), _zip=zf, _infos=table, limits=limits)
