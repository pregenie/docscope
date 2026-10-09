"""Bounded source reads and durable file writes for local documents."""

import codecs
import hashlib
import os
import stat
import tempfile
from pathlib import Path


class DocumentError(Exception):
    def __init__(self, code: str, message: str, status: int = 400, **details):
        super().__init__(message)
        self.code, self.status, self.details = code, status, details


def revision(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def within_root(root: Path, relative: str) -> Path:
    """Reject escaping paths and symlinks, including intermediate components."""
    if (
        root.is_symlink()
        or (hasattr(root, "is_junction") and root.is_junction())
        or root.resolve() != root
    ):
        raise DocumentError(
            "forbidden_path", "The selected source folder has changed or moved.", 403
        )
    part = Path(relative)
    if part.is_absolute() or ".." in part.parts or "\\" in relative or "\x00" in relative:
        raise DocumentError("forbidden_path", "The path is outside the selected folder.", 403)
    path = root
    for item in part.parts:
        path = path / item
        if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
            raise DocumentError(
                "forbidden_path", "Linked filesystem paths require a separate source.", 403
            )
    if not path.resolve().is_relative_to(root.resolve()):
        raise DocumentError("forbidden_path", "The path is outside the selected folder.", 403)
    return path


def read_source(path: Path, limit: int = 100 * 1024 * 1024) -> bytes:
    """Read a regular file with a strict byte budget and final-component check."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(fd, "rb") as handle:
            before = os.fstat(handle.fileno())
            if not stat.S_ISREG(before.st_mode):
                raise DocumentError("unsupported", "Only regular files can be opened.", 415)
            if before.st_size > limit:
                raise DocumentError("too_large", f"This file exceeds the {limit} byte limit.", 413)
            data = handle.read(limit + 1)
            after = os.fstat(handle.fileno())
            current = path.stat(follow_symlinks=False)
            if (before.st_mtime_ns, before.st_size, before.st_ino) != (
                after.st_mtime_ns,
                after.st_size,
                current.st_ino,
            ) or len(data) != after.st_size:
                raise DocumentError("revision_conflict", "The file changed while it was read.", 409)
            return data
    except FileNotFoundError as exc:
        raise DocumentError("missing", "The original file is no longer available.", 404) from exc
    except PermissionError as exc:
        raise DocumentError("permission_denied", "The original file is not readable.", 403) from exc


def decode_text(data: bytes) -> tuple[str, dict]:
    """Decode without dropping bytes and retain the metadata needed for a safe save."""
    encoding, bom = "utf-8", b""
    for marker, candidate in (
        (codecs.BOM_UTF32_LE, "utf-32-le"),
        (codecs.BOM_UTF32_BE, "utf-32-be"),
        (codecs.BOM_UTF8, "utf-8"),
        (codecs.BOM_UTF16_LE, "utf-16-le"),
        (codecs.BOM_UTF16_BE, "utf-16-be"),
    ):
        if data.startswith(marker):
            bom, encoding = marker, candidate
            break
    try:
        content = data[len(bom) :].decode(encoding, errors="strict")
    except UnicodeError as exc:
        raise DocumentError(
            "encoding_required",
            "This text is not valid Unicode. Convert a copy to UTF-8 before editing.",
            422,
        ) from exc
    if "\x00" in content:
        raise DocumentError(
            "unsupported", "Binary content cannot be treated as a text document.", 415
        )
    bare = content.replace("\r\n", "")
    endings = {
        s
        for s, found in (("crlf", "\r\n" in content), ("lf", "\n" in bare), ("cr", "\r" in bare))
        if found
    }
    newline = next(iter(endings)) if len(endings) == 1 else "mixed" if endings else "lf"
    return content, {"encoding": encoding, "bom": bom.hex(), "newline": newline}


def encode_text(content: str, original: bytes) -> bytes:
    old, meta = decode_text(original)
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    if normalized == old.replace("\r\n", "\n").replace("\r", "\n"):
        return original
    if meta["newline"] == "mixed":
        raise DocumentError(
            "mixed_newlines", "This file has mixed line endings. Save a UTF-8 copy instead.", 422
        )
    ending = {"lf": "\n", "crlf": "\r\n", "cr": "\r"}[meta["newline"]]
    return bytes.fromhex(meta["bom"]) + normalized.replace("\n", ending).encode(meta["encoding"])


def atomic_write(
    path: Path, data: bytes, mode: int = 0o600, before_replace=None, exclusive: bool = False
) -> None:
    """Replace a file without exposing a partially written destination."""
    fd, temp = tempfile.mkstemp(prefix=".docscope-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            if hasattr(os, "fchmod"):
                os.fchmod(handle.fileno(), mode)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if before_replace:
            before_replace()
        if exclusive:
            try:
                os.link(temp, path)
            except FileExistsError as exc:
                raise DocumentError(
                    "destination_exists", "This file already exists. Choose another name.", 409
                ) from exc
            os.unlink(temp)
        else:
            os.replace(temp, path)
        if os.name != "nt":
            directory = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
    except OSError as exc:
        status = 507 if exc.errno == 28 else 403 if isinstance(exc, PermissionError) else 500
        raise DocumentError(
            "save_failed", "The file could not be saved. Your draft is retained.", status
        ) from exc
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
