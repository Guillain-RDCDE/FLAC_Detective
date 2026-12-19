"""Helpers shared by every report surface (text, CSV, HTML, console, GUI)."""

from collections.abc import Iterable
from pathlib import Path

from ..analysis.new_scoring import determine_verdict


def verdict_of(result: dict) -> str:
    """The authoritative verdict of a result row.

    ``verdict`` as written by the analyzer when present; otherwise derived from
    the score with ``determine_verdict`` for rows that predate verdict
    assignment. No report surface recomputes its own cut points from the score.
    """
    return result.get("verdict") or determine_verdict(result.get("score", 0))[0]


def md5_mismatch(result: dict) -> bool:
    """True when the file's own STREAMINFO MD5 does not match its decoded audio.

    Integrity, not authenticity (``analysis/integrity.py``): reported beside the
    verdict by every surface, never folded into it.
    """
    return result.get("md5_check") == "mismatch"


MD5_MISMATCH_ADVICE = (
    "The audio decoded from this file is not the audio it was encoded from "
    "(its own MD5 checksum disagrees): the copy is damaged. Get it again."
)


def rank_by_score(results: Iterable[dict]) -> list[dict]:
    """Most suspicious first: sorted by score, descending, a missing score as 0.

    ``sorted`` is stable, so rows with equal scores keep their input order.
    """
    return sorted(results, key=lambda r: r.get("score", 0) or 0, reverse=True)


def display_path(result: dict, scan_paths: list[Path] | None, prefix: str = "") -> str:
    """The path shown to the reader: relative to the first scan root that contains it.

    Falls back to the bare filename when no root matches or anything goes wrong.
    ``prefix`` is put in front of a relative path (the text report uses a leading
    backslash to mark "relative to the scan root"; the HTML report uses none).
    Never truncated: the full path is what a reader needs to find the file.
    """
    name = result.get("filename", "Unknown")
    filepath = result.get("filepath", "")
    if scan_paths and filepath:
        try:
            p = Path(filepath)
            for root in scan_paths:
                try:
                    return f"{prefix}{p.relative_to(root)}"
                except ValueError:
                    continue
        except Exception:  # noqa: S110 - keep the filename if anything about the paths is unusable
            pass
    return str(name)
