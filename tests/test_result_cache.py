"""The result cache answers an unchanged file with the verdict it already had.

Keyed on the resolved path, the size, the modification time, the engine (the
version, the libraries and every file of the package) and the options that
change a verdict (sample duration, --deep). Anything that describes a drive
rather than a file (an error, a partial read, a reading issue) is never kept.
"""

from __future__ import annotations

import os
import sqlite3

import numpy as np
import pytest

from flac_detective import result_cache as rc
from flac_detective.analysis.diagnostic_tracker import RESULT_ISSUES_KEY
from flac_detective.cli.pool import analyze_batch


def _result(path, **extra):
    base = {
        "filepath": str(path),
        "filename": path.name,
        "verdict": "AUTHENTIC",
        "score": np.int64(12),
        "cutoff_freq": np.float64(21_000.5),
        "evidence_families": [],
        RESULT_ISSUES_KEY: [],
    }
    base.update(extra)
    return base


@pytest.fixture
def audio(tmp_path):
    path = tmp_path / "song.flac"
    path.write_bytes(b"not really audio, the cache never reads it")
    return path


def _cache(tmp_path, options="sample_duration=30.0;deep=False"):
    return rc.ResultCache(tmp_path / "c" / rc.CACHE_FILE_NAME, options)


def test_an_unchanged_file_is_answered_from_the_cache(tmp_path, audio):
    cache = _cache(tmp_path)
    assert cache.get(audio) is None
    cache.put(audio, _result(audio), rc.file_identity(audio))
    got = cache.get(audio)
    assert got is not None and cache.hits == 1
    assert got["verdict"] == "AUTHENTIC"
    # numpy scalars come back as the same numbers, not as strings
    assert got["score"] == 12 and got["cutoff_freq"] == 21_000.5
    cache.close()
    # ...and across processes: a fresh handle on the same file
    again = _cache(tmp_path)
    assert again.get(audio)["score"] == 12
    again.close()


def test_a_changed_file_is_analysed_again(tmp_path, audio):
    cache = _cache(tmp_path)
    cache.put(audio, _result(audio), rc.file_identity(audio))
    stat = audio.stat()
    os.utime(audio, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))
    assert cache.get(audio) is None
    cache.put(audio, _result(audio), rc.file_identity(audio))
    audio.write_bytes(audio.read_bytes() + b"!")
    assert cache.get(audio) is None
    cache.close()


def test_a_file_modified_during_its_analysis_is_not_stored(tmp_path, audio):
    """Its old verdict must not be kept under what the file has become."""

    class Slow:
        def analyze_file(self, path, on_progress=None):
            result = _result(path)
            path.write_bytes(b"rewritten while it was read")
            return result

    cache = _cache(tmp_path)
    assert len(list(analyze_batch([audio], Slow(), 1, result_cache=cache))) == 1
    assert cache.get(audio) is None and cache.stored == 0
    cache.close()


def test_other_options_are_other_answers(tmp_path, audio):
    shallow = _cache(tmp_path)
    shallow.put(audio, _result(audio), rc.file_identity(audio))
    deep = _cache(tmp_path, "sample_duration=30.0;deep=True")
    assert deep.get(audio) is None
    assert shallow.get(audio) is not None
    shallow.close()
    deep.close()


def test_two_scans_can_share_the_file(tmp_path, audio):
    first = _cache(tmp_path)
    first.put(audio, _result(audio), rc.file_identity(audio))
    second = _cache(tmp_path)  # opened while the first is still open
    assert second.get(audio) is not None
    second.put(audio, _result(audio, score=13), rc.file_identity(audio))
    assert first.get(audio)["score"] == 13
    first.close()
    second.close()


def test_another_engine_drops_every_row(tmp_path, audio, monkeypatch):
    cache = _cache(tmp_path)
    cache.put(audio, _result(audio), rc.file_identity(audio))
    cache.close()
    monkeypatch.setattr(rc, "_fingerprint", "another-engine")
    other = _cache(tmp_path)
    assert other.get(audio) is None
    rows = sqlite3.connect(str(other.path)).execute("SELECT COUNT(*) FROM results").fetchone()
    assert rows == (0,)
    other.close()


@pytest.mark.parametrize(
    "extra",
    [
        {"verdict": "ERROR"},
        {"partial_analysis": True},
        {"is_partial_analysis": True},
        {RESULT_ISSUES_KEY: [{"kind": "retry"}]},
    ],
)
def test_what_describes_the_drive_is_never_kept(tmp_path, audio, extra):
    cache = _cache(tmp_path)
    cache.put(audio, _result(audio, **extra), rc.file_identity(audio))
    assert cache.get(audio) is None
    cache.close()


def test_the_engine_fingerprint_covers_the_package_and_the_model():
    rc._fingerprint = None
    first = rc.engine_fingerprint()
    assert first == rc.engine_fingerprint()  # computed once per process
    assert len(first) == 64


def test_it_is_off_when_asked(monkeypatch, tmp_path):
    monkeypatch.setenv(rc.NO_CACHE_ENV, "1")
    assert rc.ResultCache.open_default(30.0, False) is None
    monkeypatch.setenv(rc.NO_CACHE_ENV, "")
    monkeypatch.setenv(rc.CACHE_DIR_ENV, str(tmp_path / "here"))
    cache = rc.ResultCache.open_default(30.0, False)
    assert cache is not None and cache.path == tmp_path / "here" / rc.CACHE_FILE_NAME
    cache.close()


class _CountingAnalyzer:
    def __init__(self):
        self.seen = []

    def analyze_file(self, path, on_progress=None):
        self.seen.append(path)
        return _result(path)


def test_a_batch_analyses_only_what_the_cache_does_not_know(tmp_path):
    files = []
    for i in range(3):
        f = tmp_path / f"{i}.flac"
        f.write_bytes(bytes([i]) * 10)
        files.append(f)
    cache = _cache(tmp_path)
    analyzer = _CountingAnalyzer()
    events = []
    first = dict(analyze_batch(files, analyzer, 1, on_event=events.append, result_cache=cache))
    assert len(first) == 3 and len(analyzer.seen) == 3

    files[1].write_bytes(b"changed")
    analyzer.seen.clear()
    events.clear()
    second = dict(analyze_batch(files, analyzer, 1, on_event=events.append, result_cache=cache))
    assert analyzer.seen == [files[1]]
    assert set(second) == set(files)
    # every file, cached or not, gets the "done" its consumer waits for
    # (this fake analyzer emits nothing itself, so these are the cache's own)
    done = [str(e.file) for e in events if e.stage == "done"]
    assert done == [str(files[0]), str(files[2])]
    cache.close()


def test_the_cli_flag_exists():
    from flac_detective.cli.args import build_parser

    assert build_parser().parse_args(["--no-cache", "x"]).no_cache is True
    assert build_parser().parse_args(["x"]).no_cache is False
