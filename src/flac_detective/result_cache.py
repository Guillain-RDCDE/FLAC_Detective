"""Remember the verdict of a file that has not changed since it was analysed.

A library is scanned again and again — after a few albums are added, after a
download finishes — and every scan used to analyse every file from scratch.
The verdict of a file is a function of its bytes, of the engine that read them
and of the options it was read with, so when none of those has moved, the
answer is already known. This module keeps it.

**What makes an entry valid.** A row is used only when ALL of these match:

* the file: its absolute path, its size in bytes and its modification time to
  the nanosecond. A file rewritten in place gets a new modification time; one
  replaced by a different file of the same size, at the same path, in the same
  nanosecond, is the case this cannot see, and ``--no-cache`` is the answer to it.
  Both are read before the analysis, and a file that changed during it is not kept;
* the engine: a fingerprint of the package version, of every source file of the
  package and of the shipped model, and of the versions of the numeric
  libraries underneath (numpy, scipy, soundfile, libsndfile, torch, librosa) —
  because a different scipy can move a last digit, and a last digit can sit on
  a threshold. Any change gives a new fingerprint, and rows written by any other
  fingerprint are deleted when the cache is opened: they can never be read again;
* the options that change what is read: the sample duration and ``--deep``.

**What is never stored.** An ``ERROR`` result, a partial read, and any result
whose analysis met a reading issue (a retry, a repair): those depend on the
state of a drive at one moment, not on the file, and the next scan must look
again. Nothing is stored either when ``--repair-in-place`` is on, since that
mode may rewrite the file it reads.

The cache lives in one SQLite file in the user's cache directory
(``%LOCALAPPDATA%\\flac-detective`` on Windows, ``$XDG_CACHE_HOME`` or
``~/.cache`` elsewhere, or ``FLAC_DETECTIVE_CACHE_DIR``), is written only by the
parent process — workers never touch it — and is safe to delete at any time.
A cache that cannot be opened is no cache: the scan runs as it always did.

The rule itself (:func:`file_identity`, :func:`engine_fingerprint`,
:func:`options_key`, :func:`is_storable`) is written here once. An interrupted
scan resumes by it too: see ``tracker.py``.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sqlite3
import sys
from importlib import metadata
from pathlib import Path
from typing import Any

from .__version__ import __version__

logger = logging.getLogger(__name__)

CACHE_FILE_NAME = "results.sqlite3"

# Environment switches: a directory for the cache file, or "1" to turn it off.
CACHE_DIR_ENV = "FLAC_DETECTIVE_CACHE_DIR"
NO_CACHE_ENV = "FLAC_DETECTIVE_NO_CACHE"

_PACKAGE_DIR = Path(__file__).resolve().parent
_ENGINE_SUFFIXES = {".py", ".pt", ".json"}
_LIBRARIES = ("numpy", "scipy", "soundfile", "torch", "librosa", "mutagen")

_fingerprint: str | None = None


def default_cache_dir() -> Path:
    """Where the cache file goes when nothing says otherwise."""
    override = os.environ.get(CACHE_DIR_ENV)
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return base / "flac-detective"


def _library_versions() -> list[str]:
    versions = []
    for name in _LIBRARIES:
        try:
            versions.append(f"{name}={metadata.version(name)}")
        except metadata.PackageNotFoundError:
            versions.append(f"{name}=absent")
    try:
        import soundfile

        versions.append(f"libsndfile={soundfile.__libsndfile_version__}")
    except Exception:  # noqa: BLE001 - an unreadable version is still a version
        versions.append("libsndfile=unknown")
    return versions


def engine_fingerprint() -> str:
    """A hash of everything that decides a verdict, computed once per process."""
    global _fingerprint
    if _fingerprint is None:
        digest = hashlib.sha256()
        digest.update(__version__.encode())
        for line in _library_versions():
            digest.update(line.encode())
        for path in sorted(_PACKAGE_DIR.rglob("*")):
            if path.suffix in _ENGINE_SUFFIXES and "__pycache__" not in path.parts:
                digest.update(path.relative_to(_PACKAGE_DIR).as_posix().encode())
                digest.update(path.read_bytes())
        _fingerprint = digest.hexdigest()
    return _fingerprint


def options_key(sample_duration: float, deep: bool) -> str:
    """The options that change what is read, as one comparable string."""
    return f"sample_duration={float(sample_duration)!r};deep={bool(deep)}"


def file_identity(filepath: Path) -> tuple[str, int, int] | None:
    """Resolved path, size and modification time (ns), or None if unreadable."""
    try:
        stat = filepath.stat()
        return str(filepath.resolve()), stat.st_size, stat.st_mtime_ns
    except OSError:
        return None


def as_asked(result: dict, filepath: Path) -> dict:
    """``result`` under the path the caller asked for.

    A result is found by its resolved path, which may be spelled otherwise.
    """
    return {**result, "filepath": str(filepath), "filename": Path(filepath).name}


def _jsonable(value: Any) -> Any:
    """Plain Python for json: numpy scalars to their value, never to a string."""
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(v) for v in value]
    item = getattr(value, "item", None)
    if callable(item) and type(value).__module__ == "numpy":
        return item()
    return value


def is_storable(result: dict) -> bool:
    """Whether a result describes the file, rather than the state of a drive."""
    from .analysis.diagnostic_tracker import RESULT_ISSUES_KEY

    if result.get("verdict") in (None, "ERROR"):
        return False
    if result.get("partial_analysis") or result.get("is_partial_analysis"):
        return False
    return not result.get(RESULT_ISSUES_KEY)


class ResultCache:
    """The verdicts of unchanged files, for one engine and one set of options."""

    def __init__(self, path: Path, options: str):
        """Open (or create) the cache file at ``path`` for these ``options``.

        Raises:
            sqlite3.Error or OSError when the file cannot be opened or created.
        """
        self.path = path
        self.options = options
        self.fingerprint = engine_fingerprint()
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), timeout=5)
        # Two scans may share the file (the CLI and the GUI, two terminals):
        # with a write-ahead log a reader never waits for a writer, and every
        # result is committed as it is stored, so no scan holds the write lock
        # for longer than one row (a lock held across analyses made a second
        # scan wait its five seconds and give up on its cache).
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=NORMAL")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS results ("
            " path TEXT NOT NULL, size INTEGER NOT NULL, mtime_ns INTEGER NOT NULL,"
            " engine TEXT NOT NULL, options TEXT NOT NULL, result TEXT NOT NULL,"
            " PRIMARY KEY (path, engine, options))"
        )
        # Rows from any other engine can never match again: drop them now.
        self._db.execute("DELETE FROM results WHERE engine != ?", (self.fingerprint,))
        self._db.commit()
        self.hits = 0
        self.stored = 0

    @classmethod
    def open_default(cls, sample_duration: float, deep: bool) -> ResultCache | None:
        """The user's cache for these options, or None if off or unavailable."""
        if os.environ.get(NO_CACHE_ENV, "").strip() not in ("", "0"):
            return None
        try:
            return cls(default_cache_dir() / CACHE_FILE_NAME, options_key(sample_duration, deep))
        except (sqlite3.Error, OSError) as exc:
            logger.warning("Result cache unavailable (%s); every file will be analysed", exc)
            return None

    def get(self, filepath: Path) -> dict | None:
        """The stored result for ``filepath`` if it is still valid, else None."""
        ident = file_identity(Path(filepath))
        if ident is None:
            return None
        try:
            row = self._db.execute(
                "SELECT result FROM results WHERE path = ? AND size = ? AND mtime_ns = ?"
                " AND engine = ? AND options = ?",
                (*ident, self.fingerprint, self.options),
            ).fetchone()
        except sqlite3.Error as exc:
            logger.debug("Result cache read failed for %s: %s", filepath, exc)
            return None
        if row is None:
            return None
        try:
            loaded = json.loads(row[0])
        except ValueError:
            return None
        if not isinstance(loaded, dict):
            return None
        self.hits += 1
        return as_asked(loaded, filepath)

    def put(self, filepath: Path, result: dict, before: tuple[str, int, int] | None) -> None:
        """Store ``result`` for ``filepath`` when it is storable. Never raises.

        ``before`` is the :func:`file_identity` taken before the analysis. A file
        that is no longer the same was modified while it was read: its result
        belongs to neither version and is not stored.
        """
        ident = file_identity(Path(filepath))
        if ident is None or ident != before or not is_storable(result):
            return
        try:
            payload = json.dumps(_jsonable(result), ensure_ascii=False, allow_nan=True)
            self._db.execute(
                "INSERT OR REPLACE INTO results VALUES (?, ?, ?, ?, ?, ?)",
                (*ident, self.fingerprint, self.options, payload),
            )
            self._db.commit()
            self.stored += 1
        except (sqlite3.Error, TypeError, ValueError) as exc:
            logger.debug("Result cache write failed for %s: %s", filepath, exc)

    def close(self) -> None:
        """Commit and close. Safe to call twice."""
        try:
            self._db.commit()
            self._db.close()
        except sqlite3.Error:
            pass
