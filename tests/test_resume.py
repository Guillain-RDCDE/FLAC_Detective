"""An interrupted scan resumes only the results that are still valid.

``progress.json`` used to hold a file as done on its path alone, as it was
spelled: a scan interrupted in normal mode and relaunched with ``--deep`` kept
its fast results, and one relaunched under another spelling of the folder listed
the same files twice. The rule is now the one of the result cache: same file
(resolved path, size, modification time), same engine, same options.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from flac_detective import main as fd_main
from flac_detective import result_cache as rc
from flac_detective import tracker as tracker_module
from flac_detective.analysis.diagnostic_tracker import RESULT_ISSUES_KEY
from flac_detective.cli import console as fd_console
from flac_detective.cli import pool
from flac_detective.tracker import ProgressTracker


class _Analyzer:
    """Stands in for FLACAnalyzer: says how it was asked, and can be interrupted."""

    seen: list[str] = []  # noqa: RUF012 - reset by the fixture
    interrupt_at: int | None = None
    verdicts: dict[str, dict] = {}  # noqa: RUF012 - reset by the fixture

    def __init__(self, sample_duration=30.0, deep=False, repair_in_place=False):
        self.reason = f"duration={sample_duration} deep={deep}"

    def analyze_file(self, path, on_progress=None):
        if len(_Analyzer.seen) == _Analyzer.interrupt_at:
            raise KeyboardInterrupt
        _Analyzer.seen.append(path.name)
        return {
            "filepath": str(path),
            "filename": path.name,
            "verdict": "AUTHENTIC",
            "score": path.stat().st_size,
            "reason": self.reason,
            RESULT_ISSUES_KEY: [],
            **_Analyzer.verdicts.get(path.name, {}),
        }


@pytest.fixture(autouse=True)
def _fake_engine(monkeypatch):
    monkeypatch.setattr(pool, "FLACAnalyzer", _Analyzer)
    monkeypatch.setattr(pool, "log_formatted_result", lambda *a, **k: None)
    monkeypatch.setattr(fd_console, "HAS_RICH", False)
    monkeypatch.setattr(pool.analysis_config, "MAX_WORKERS", 1)
    monkeypatch.setattr(pool.analysis_config, "SAVE_INTERVAL", 1)
    monkeypatch.setattr(_Analyzer, "seen", [])
    monkeypatch.setattr(_Analyzer, "verdicts", {})
    monkeypatch.setattr(_Analyzer, "interrupt_at", None)


@pytest.fixture
def work(tmp_path):
    path = tmp_path / "work"
    path.mkdir()
    return path


@pytest.fixture
def music(tmp_path):
    return _folder(tmp_path / "music")


def _folder(path: Path) -> Path:
    path.mkdir()
    for i in range(4):
        (path / f"{path.name}{i}.flac").write_bytes(b"x" * (10 + i))
    return path


def _files(folder: Path) -> list[Path]:
    return sorted(folder.glob("*.flac"))


def _scan(files, work, use_cache=False, **options):
    _Analyzer.seen.clear()
    return pool.run_analysis_loop(files, [], work, use_cache=use_cache, **options)


def _interrupted_scan(files, work, after=3, **options):
    _Analyzer.interrupt_at = after
    with pytest.raises(KeyboardInterrupt):
        _scan(files, work, **options)
    _Analyzer.interrupt_at = None


def _progress(work) -> dict:
    return json.loads((work / "progress.json").read_text(encoding="utf-8"))


def test_the_same_scan_resumes_where_it_stopped(music, work):
    files = _files(music)
    whole = _scan(files, work)
    _interrupted_scan(files, work)
    assert _scan(files, work) == whole
    assert _Analyzer.seen == [files[3].name]
    assert not (work / "progress.json").exists()


def test_an_interruption_saves_every_result_it_had(music, work, monkeypatch):
    monkeypatch.setattr(pool.analysis_config, "SAVE_INTERVAL", 50)
    _interrupted_scan(_files(music), work)
    assert len(_progress(work)["results"]) == 3
    assert [p.name for p in work.iterdir()] == ["progress.json"]


@pytest.mark.parametrize("options", [{"deep": True}, {"sample_duration": 60.0}])
def test_other_options_start_again(music, work, options):
    files = _files(music)
    expected = _scan(files, work, **options)
    _interrupted_scan(files, work)
    assert _scan(files, work, **options) == expected
    assert len(_Analyzer.seen) == 4


def test_another_engine_starts_again(music, work, monkeypatch):
    files = _files(music)
    _interrupted_scan(files, work)
    monkeypatch.setattr(rc, "_fingerprint", "another-engine")
    assert len(_scan(files, work)) == 4
    assert len(_Analyzer.seen) == 4


def test_another_folder_does_not_inherit_the_rows_of_the_first(music, work, tmp_path):
    other = _files(_folder(tmp_path / "other"))
    _interrupted_scan(_files(music), work)
    assert [r["filepath"] for r in _scan(other, work)] == [str(f) for f in other]


def test_part_of_the_first_scan_keeps_only_its_own_rows(music, work):
    files = _files(music)
    _interrupted_scan(files, work)
    assert [r["filename"] for r in _scan(files[1:2], work)] == [files[1].name]
    assert _Analyzer.seen == []


@pytest.mark.parametrize("change", ["content", "date"])
def test_a_modified_file_is_analysed_again(music, work, change):
    files = _files(music)
    _interrupted_scan(files, work)
    if change == "content":
        files[1].write_bytes(b"y" * 99)
    else:
        stat = files[1].stat()
        os.utime(files[1], ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))
    results = _scan(files, work)
    assert sorted(r["filename"] for r in results) == [f.name for f in files]
    assert _Analyzer.seen == [files[1].name, files[3].name]
    if change == "content":
        assert next(r for r in results if r["filename"] == files[1].name)["score"] == 99


@pytest.mark.parametrize("use_cache", [False, True])
def test_a_file_modified_during_the_scan_is_analysed_again(
    music, work, tmp_path, monkeypatch, use_cache
):
    """What identifies the file is read before its analysis, not after."""
    monkeypatch.setenv(rc.CACHE_DIR_ENV, str(tmp_path / "cache"))
    monkeypatch.delenv(rc.NO_CACHE_ENV, raising=False)
    files = _files(music)
    analyze = _Analyzer.analyze_file

    def rewritten_meanwhile(self, path, on_progress=None):
        result = analyze(self, path)
        if path == files[1]:
            path.write_bytes(b"y" * 99)
        return result

    with monkeypatch.context() as during:
        during.setattr(_Analyzer, "analyze_file", rewritten_meanwhile)
        _interrupted_scan(files, work, use_cache=use_cache)
    results = _scan(files, work, use_cache=use_cache)
    assert _Analyzer.seen == [files[1].name, files[3].name]
    assert next(r for r in results if r["filename"] == files[1].name)["score"] == 99


@pytest.mark.parametrize("relative_first", [True, False])
def test_relative_and_absolute_paths_are_the_same_file(music, work, monkeypatch, relative_first):
    monkeypatch.chdir(music.parent)
    relative = _files(Path("music"))
    absolute = _files(music)
    first, second = (relative, absolute) if relative_first else (absolute, relative)
    _interrupted_scan(first, work)
    results = _scan(second, work)
    # No file twice, and every row under the path this scan was given.
    assert [r["filepath"] for r in results] == [str(f) for f in second]
    assert len(_Analyzer.seen) == 1


def test_what_describes_the_drive_is_read_again(music, work):
    files = _files(music)
    _Analyzer.verdicts = {
        files[0].name: {"verdict": "ERROR"},
        files[1].name: {"is_partial_analysis": True},
    }
    _interrupted_scan(files, work)
    assert len(_progress(work)["results"]) == 3
    _Analyzer.verdicts = {}
    results = _scan(files, work)
    assert _Analyzer.seen == [files[0].name, files[1].name, files[3].name]
    assert {r["verdict"] for r in results} == {"AUTHENTIC"} and len(results) == 4


def test_a_failed_file_stays_in_the_report_of_its_own_scan(music, work):
    files = _files(music)
    _Analyzer.verdicts = {files[0].name: {"verdict": "ERROR"}}
    assert [r["verdict"] for r in _scan(files, work)] == ["ERROR"] + ["AUTHENTIC"] * 3


def _older_version(path: Path, files: list[Path]) -> None:
    """The progress.json of 2.7.0 and before: paths and results, nothing else."""
    results = [{"filepath": str(f), "filename": f.name, "verdict": "AUTHENTIC"} for f in files]
    data = {
        "processed_files": [str(f) for f in files],
        "results": results,
        "total_files": 4,
        "current_index": len(files),
        "start_time": "2026-12-01T10:00:00",
        "last_update": "2026-12-01T10:05:00",
    }
    path.write_text(json.dumps(data), encoding="utf-8")


def test_the_file_of_an_older_version_is_analysed_again(music, work, caplog):
    files = _files(music)
    _older_version(work / "progress.json", files[:3])
    with caplog.at_level("INFO"):
        assert len(_scan(files, work)) == 4
    assert len(_Analyzer.seen) == 4
    assert any("3 saved result(s) not resumed" in r.message for r in caplog.records)
    assert not any(r.levelname in ("WARNING", "ERROR") for r in caplog.records)


@pytest.mark.parametrize("content", ["", "{", "[]", "null", "[1, 2]", '{"results": 3}'])
def test_an_unreadable_file_starts_again(music, work, content):
    (work / "progress.json").write_text(content, encoding="utf-8")
    assert len(_scan(_files(music), work)) == 4


def test_a_save_that_fails_leaves_the_last_good_one(music, work, monkeypatch):
    files = _files(music)
    tracker = ProgressTracker(work / "progress.json")
    tracker.add_result(_Analyzer().analyze_file(files[0]))
    tracker.save()

    def cut_short(data, stream, **kwargs):
        stream.write('{"results": [')
        raise KeyboardInterrupt

    with monkeypatch.context() as interrupted:
        interrupted.setattr(json, "dump", cut_short)
        with pytest.raises(KeyboardInterrupt):
            tracker.save()
    assert len(_progress(work)["results"]) == 1
    assert [p.name for p in work.iterdir()] == ["progress.json"]


def test_an_interruption_before_any_result_keeps_the_earlier_save(music, work):
    files = _files(music)
    _interrupted_scan(files, work)
    saved = _progress(work)
    _interrupted_scan(files, work, after=0, deep=True)
    assert _progress(work) == saved


@pytest.mark.parametrize("refusals", [1, 99])
def test_a_refused_replacement_still_saves(music, work, monkeypatch, refusals):
    """Windows, while another program holds progress.json open."""
    replace = os.replace
    calls = []

    def refused(source, target):
        calls.append(target)
        if len(calls) <= refusals:
            raise PermissionError(13, "Access is denied")
        replace(source, target)

    monkeypatch.setattr(tracker_module.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(tracker_module.os, "replace", refused)
    _interrupted_scan(_files(music), work)
    assert len(_progress(work)["results"]) == 3
    assert [p.name for p in work.iterdir()] == ["progress.json"]


@pytest.mark.parametrize("saved", [True, False])
def test_ctrl_c_announces_a_save_only_if_there_is_one(music, work, monkeypatch, capsys, saved):
    if not saved:
        monkeypatch.setattr(ProgressTracker, "save", lambda self: False)
    _Analyzer.interrupt_at = 2
    monkeypatch.setattr(fd_main, "_run", lambda: _scan(_files(music), work))
    with pytest.raises(SystemExit):
        fd_main.main()
    out = capsys.readouterr().out
    assert (f"Progress is saved in {work / 'progress.json'}" in out) is saved
    assert ("No new progress was saved" in out) is not saved
    assert (work / "progress.json").exists() is saved


def test_a_file_modified_under_the_same_tracker_has_one_row(music, work):
    path = _files(music)[0]
    tracker = ProgressTracker(work / "progress.json")
    for content in (b"first", b"the second one"):
        path.write_bytes(content)
        assert not tracker.is_processed(str(path))
        tracker.add_result(_Analyzer().analyze_file(path))
        assert tracker.is_processed(str(path))
    assert [r["score"] for r in tracker.get_results()] == [len(b"the second one")]
    assert tracker.get_progress()[0] == 1


def test_the_public_loop_still_works(music, work, monkeypatch):
    """The loop of the API reference: is_processed, add_result, save."""
    monkeypatch.chdir(music.parent)
    analyzer = _Analyzer()

    def loop(files):
        tracker = ProgressTracker(progress_file=work / "progress.json")
        for path in files:
            if not tracker.is_processed(str(path)):
                tracker.add_result(analyzer.analyze_file(path))
        tracker.save()
        return tracker

    assert len(loop(_files(Path("music"))[:2]).get_results()) == 2
    files = _files(music)
    files[0].write_bytes(b"modified since")
    _Analyzer.seen.clear()
    tracker = loop(files)
    assert _Analyzer.seen == [files[0].name, files[2].name, files[3].name]
    assert len(tracker.get_results()) == 4
    assert tracker.get_progress()[0] == 4
    assert not tracker.is_processed(str(music / "absent.flac"))
