"""Analysis progress management module.

``progress.json`` lets an interrupted scan resume. A saved result is resumed only
when it is still the answer the scan would give: same file (resolved path, size,
modification time), same engine, same options, and a result that describes the
file rather than a reading problem. That is the rule of the result cache, and it
is taken from ``result_cache.py``. Anything else is analysed again.
"""

import json
import logging
import os
import shutil
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

from .result_cache import as_asked, engine_fingerprint, file_identity, is_storable

logger = logging.getLogger(__name__)


def _convert_numpy_types(obj: Any) -> Any:
    """Convert numpy types to Python native types for JSON serialization.

    Args:
        obj: Object that may contain numpy types.

    Returns:
        Object with numpy types converted to Python native types.
    """
    if isinstance(obj, np.bool_):
        return bool(obj)
    elif isinstance(obj, np.integer):
        return int(obj)
    elif isinstance(obj, np.floating):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, dict):
        return {key: _convert_numpy_types(value) for key, value in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [_convert_numpy_types(item) for item in obj]
    else:
        return obj


def _put_in_place(written: Path, target: Path) -> None:
    """Moves a file written in full over ``target``.

    On Windows this is refused while another program holds ``target`` open. That
    is usually brief; if it lasts, the content is copied into the file instead,
    which such a program does not prevent.
    """
    for _ in range(3):
        try:
            os.replace(written, target)
            return
        except PermissionError:
            time.sleep(0.1)
    shutil.copyfile(written, target)


class ProgressTracker:
    """Progress management and resume after interruption."""

    def __init__(self, progress_file: Path | None = None, options: str = ""):
        """Initializes the tracker.

        Args:
            progress_file: Path to progress file (default 'progress.json').
            options: The options the files are analysed with, as given by
                ``result_cache.options_key``. Results saved under other options
                are not resumed.
        """
        if progress_file is None:
            progress_file = Path("progress.json")
        self.progress_file = progress_file
        self.options = options
        # What each file was before its analysis, by the path it was asked under.
        self._asked: dict[str, tuple[str, int, int] | None] = {}
        self.data: dict = self._load()
        self._index_rows()

    def _load(self) -> dict:
        """Loads progress state, without the results that are no longer valid.

        Returns:
            Dictionary containing progress state.
        """
        now = datetime.now().isoformat()
        data: dict = {
            "engine": engine_fingerprint(),
            "options": self.options,
            "processed_files": [],
            "identities": [],  # one per result, in the same order
            "results": [],
            "total_files": 0,
            "current_index": 0,
            "start_time": now,
            "last_update": now,
        }
        if not self.progress_file.exists():
            return data
        try:
            with open(self.progress_file, encoding="utf-8") as f:
                saved = dict(json.load(f))
            valid = self._still_valid(saved)
            dropped = len(saved["results"]) - len(valid)
        except Exception as e:
            logger.warning(f"Unable to load progress.json: {e}")
            return data

        if dropped:
            logger.info(
                f"{dropped} saved result(s) not resumed: the file, the options or the "
                "version has changed, or the file could not be read properly"
            )
        if valid:
            data["start_time"] = saved.get("start_time", now)
            data["total_files"] = saved.get("total_files", 0)
            self._set_results(data, valid)
        return data

    def _still_valid(self, saved: dict) -> list[tuple[tuple, dict]]:
        """The saved results this scan would find again, each with its identity.

        A file from a version that recorded neither engine nor options cannot be
        checked, so nothing in it is kept.
        """
        if saved.get("engine") != engine_fingerprint() or saved.get("options") != self.options:
            return []
        valid = []
        # An older version may have added results of its own, without identities,
        # at the end: zip leaves them out.
        for recorded, result in zip(saved["identities"], saved["results"], strict=False):
            if recorded is None or not is_storable(result):
                continue
            identity = tuple(recorded)
            if file_identity(Path(identity[0])) == identity:
                valid.append((identity, result))
        return valid

    @staticmethod
    def _set_results(data: dict, rows: list[tuple[tuple, dict]]) -> None:
        """Makes ``rows`` the whole of what is done."""
        data["identities"] = [identity for identity, _ in rows]
        data["results"] = [result for _, result in rows]
        data["processed_files"] = [result["filepath"] for _, result in rows]
        data["current_index"] = len(rows)

    def _index_rows(self) -> None:
        """Finds the row of each file by its resolved path."""
        self._rows = {
            identity[0]: row
            for row, identity in enumerate(self.data["identities"])
            if identity is not None
        }

    def _identify(self, filepath: str) -> tuple[str, int, int] | None:
        """Notes what the file is now, ahead of its analysis.

        Taken before rather than after, so that a file modified while the scan
        runs does not match its own result on resume.
        """
        identity = file_identity(Path(filepath))
        self._asked[filepath] = identity
        return identity

    def save(self) -> bool:
        """Saves current state.

        Written beside the file and then moved over it: a second Ctrl-C during
        the save leaves the previous one intact. Copied over it only when the
        system refuses the move. With no result there is nothing to resume, and
        an earlier save is left as it is.

        Returns:
            True if the results are on disk, False otherwise.
        """
        if not self.data["results"]:
            return False
        self.data["last_update"] = datetime.now().isoformat()
        partial = self.progress_file.with_name(self.progress_file.name + ".tmp")
        try:
            # Convert numpy types to Python native types before serialization
            data_to_save = _convert_numpy_types(self.data)
            try:
                with open(partial, "w", encoding="utf-8") as f:
                    json.dump(data_to_save, f, indent=2, ensure_ascii=False)
                _put_in_place(partial, self.progress_file)
            finally:
                partial.unlink(missing_ok=True)
        except Exception as e:
            logger.error(f"Error saving progress.json: {e}")
            return False
        return True

    def resume(self, files: list[Path]) -> list[Path]:
        """Limits the saved results to ``files`` and tells what is left to do.

        Results for files outside this scan are forgotten, and the others take
        the path the file is asked under here, however it was spelled before.

        Args:
            files: Every file of the scan.

        Returns:
            The files that have no valid result yet.
        """
        saved = dict(zip(self.data["identities"], self.data["results"], strict=False))
        rows = []
        left = []
        for path in files:
            identity = self._identify(str(path))
            if identity is not None and identity in saved:
                rows.append((identity, as_asked(saved[identity], path)))
            else:
                left.append(path)
        self._set_results(self.data, rows)
        self._index_rows()
        return left

    def is_processed(self, filepath: str) -> bool:
        """Checks if a file has already been processed, and has not changed since.

        Args:
            filepath: File path, absolute or relative.

        Returns:
            True if file has already been processed, False otherwise.
        """
        identity = self._identify(filepath)
        if identity is None or identity[0] not in self._rows:
            return False
        return bool(self.data["identities"][self._rows[identity[0]]] == identity)

    def add_result(self, result: dict):
        """Adds an analysis result, in place of the one of an earlier version of the file.

        Args:
            result: Dictionary containing analysis result.
        """
        filepath = result["filepath"]
        if filepath not in self._asked:
            self._identify(filepath)
        identity = self._asked[filepath]
        if identity is not None:
            row = self._rows.get(identity[0])
            if row is not None and self.data["identities"][row] != identity:
                self.data["results"][row] = result
                self.data["processed_files"][row] = filepath
                self.data["identities"][row] = identity
                return
            self._rows[identity[0]] = len(self.data["results"])
        self.data["results"].append(result)
        self.data["processed_files"].append(filepath)
        self.data["identities"].append(identity)
        self.data["current_index"] += 1

    def get_results(self) -> list[dict]:
        """Returns all results.

        Returns:
            List of analysis results.
        """
        return list(self.data["results"])

    def set_total(self, total: int):
        """Sets total number of files.

        Args:
            total: Total number of files to process.
        """
        self.data["total_files"] = total

    def get_progress(self) -> tuple[int, int]:
        """Returns current progress.

        Returns:
            Tuple (processed files, total).
        """
        return self.data["current_index"], self.data["total_files"]

    def cleanup(self):
        """Deletes the progress file after successful completion."""
        if self.progress_file.exists():
            try:
                self.progress_file.unlink()
                logger.info(f"Progress file deleted: {self.progress_file}")
            except Exception as e:
                logger.warning(f"Unable to delete progress file: {e}")
