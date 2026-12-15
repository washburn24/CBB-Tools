"""Local copies of downloaded data.

Each source is downloaded at most once per cache period. Downloads are written to a temporary
file and only moved into place once they have downloaded completely and passed a sanity check,
so a timeout, an error page or a bot challenge can never overwrite a good local copy.
"""
from __future__ import annotations

import ast
import os
import tempfile
import time
from datetime import timedelta
from pathlib import Path
from typing import Callable, Iterator, Optional

from . import report, web


def age(path: Path) -> Optional[timedelta]:
    """How old a file is, or None if it doesn't exist."""
    try:
        return timedelta(seconds=time.time() - path.stat().st_mtime)
    except FileNotFoundError:
        return None


def is_stale(path: Path, max_age: timedelta) -> bool:
    file_age = age(path)
    return file_age is None or file_age > max_age


def write_atomic(path: Path, text: str) -> None:
    """Write text to path so that readers see either the old file or the new one, never a partial one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    # mkstemp creates owner-only files; keep the existing file's permissions (or the usual 644)
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def refresh(path: Path, url: str, max_age: timedelta, label: str,
            looks_valid: Callable[[str], bool] = lambda text: bool(text.strip())) -> Path:
    """Return path, downloading url into it first if the local copy is missing or older than max_age.

    If the download fails but an older copy exists, that copy is used with a warning.
    """
    if not is_stale(path, max_age):
        return path
    report.status("\nFetching updated online data from %s (local copy stale or missing)..." % label, end="")
    try:
        text = web.get_text(url)
        if not looks_valid(text):
            raise web.FetchError(f"{url} did not return the expected data (blocked, or the page changed?)")
    except web.FetchError as err:
        if not path.exists():
            raise
        report.warn("\nWARNING! %s\nUsing the local copy from %s ago." % (err, _describe(age(path))))
        return path
    write_atomic(path, text)
    return path


def read_lines(path: Path) -> Iterator[str]:
    """Yield the lines of a cached file without their line endings.

    Older copies were saved with each line written as a Python bytes literal (b'...\\n'). Those are
    decoded transparently, so legacy and freshly downloaded files read the same way.
    """
    with open(path, encoding="utf-8", errors="replace", newline="") as f:
        first = f.readline()
        legacy = first.startswith(("b'", 'b"'))
        f.seek(0)
        for line in f:
            line = line.rstrip("\r\n")
            if legacy and line.startswith(("b'", 'b"')):
                line = ast.literal_eval(line).decode("utf-8", errors="replace").rstrip("\r\n")
            yield line


def read_text(path: Path) -> str:
    return "\n".join(read_lines(path))


def _describe(file_age: Optional[timedelta]) -> str:
    if file_age is None:
        return "an unknown time"
    hours = file_age.total_seconds() / 3600
    return "%.0f hours" % hours if hours < 48 else "%.0f days" % (hours / 24)
