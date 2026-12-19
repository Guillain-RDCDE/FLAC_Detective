"""The STREAMINFO MD5 check (analysis/integrity.py): integrity beside the verdict."""

from __future__ import annotations

import numpy as np
import pytest
import soundfile as sf

from flac_detective.analysis.audio_cache import AudioCache
from flac_detective.analysis.integrity import (
    MISMATCH,
    NOT_CHECKED,
    NOT_SET,
    VERIFIED,
    streaminfo_md5_check,
)

# 'fLaC' (4 bytes), the STREAMINFO block header (4 bytes), then 34 bytes of
# STREAMINFO whose last 16 are the MD5.
_MD5_START, _MD5_END = 4 + 4 + 18, 4 + 4 + 34


def _write_flac(path, bits: int, channels: int = 2, seconds: float = 1.5):
    rng = np.random.default_rng(bits)
    frames = int(44100 * seconds)
    peak = (1 << (bits - 1)) - 1
    ints = rng.integers(-peak, peak, size=(frames, channels))
    subtype = {8: "PCM_S8", 16: "PCM_16", 24: "PCM_24"}[bits]
    sf.write(path, ints / float(1 << (bits - 1)), 44100, subtype=subtype, format="FLAC")
    return path


def _patch_md5(path, new: bytes) -> None:
    data = bytearray(path.read_bytes())
    assert data[:4] == b"fLaC"
    data[_MD5_START:_MD5_END] = new
    path.write_bytes(bytes(data))


def _check(path) -> str:
    cache = AudioCache(path)
    try:
        cache.get_full_audio()
        return streaminfo_md5_check(path, cache)
    finally:
        cache.clear()


@pytest.mark.parametrize("bits", [8, 16, 24])
def test_a_clean_file_is_verified(tmp_path, bits):
    assert _check(_write_flac(tmp_path / f"clean{bits}.flac", bits)) == VERIFIED


def test_a_mono_file_is_verified(tmp_path):
    assert _check(_write_flac(tmp_path / "mono.flac", 16, channels=1)) == VERIFIED


def test_audio_that_is_not_the_encoded_audio_is_a_mismatch(tmp_path):
    path = _write_flac(tmp_path / "tampered.flac", 16)
    stored = bytearray(path.read_bytes()[_MD5_START:_MD5_END])
    stored[0] ^= 0xFF
    _patch_md5(path, bytes(stored))
    assert _check(path) == MISMATCH


def test_an_md5_left_blank_by_the_encoder_is_not_set(tmp_path):
    path = _write_flac(tmp_path / "blank.flac", 16)
    _patch_md5(path, bytes(16))
    assert _check(path) == NOT_SET


def test_nothing_is_claimed_without_the_decode(tmp_path):
    path = _write_flac(tmp_path / "unread.flac", 16)
    cache = AudioCache(path)  # nothing decoded yet: the check never decodes
    assert streaminfo_md5_check(path, cache) == NOT_CHECKED
    assert streaminfo_md5_check(path, None) == NOT_CHECKED


def test_a_wav_is_not_checked(tmp_path):
    path = tmp_path / "plain.wav"
    sf.write(path, np.zeros((4410, 2)), 44100, subtype="PCM_16")
    cache = AudioCache(path)
    cache.get_full_audio()
    assert streaminfo_md5_check(path, cache) == NOT_CHECKED


def test_the_analysis_reports_it_beside_the_verdict(tmp_path):
    from flac_detective.analysis.analyzer import FLACAnalyzer

    clean = _write_flac(tmp_path / "clean.flac", 16, seconds=3)
    tampered = _write_flac(tmp_path / "tampered.flac", 16, seconds=3)
    stored = bytearray(tampered.read_bytes()[_MD5_START:_MD5_END])
    stored[5] ^= 0x01
    _patch_md5(tampered, bytes(stored))

    analyzer = FLACAnalyzer()
    a = analyzer.analyze_file(clean)
    b = analyzer.analyze_file(tampered)
    assert a["md5_check"] == VERIFIED
    assert b["md5_check"] == MISMATCH
    # Integrity never enters the verdict: same audio, same answer.
    assert (a["verdict"], a["score"]) == (b["verdict"], b["score"])


def _rows():
    return [
        {
            "filename": "ok.flac",
            "filepath": "/m/ok.flac",
            "verdict": "AUTHENTIC",
            "score": 0,
            "md5_check": VERIFIED,
        },
        {
            "filename": "bad.flac",
            "filepath": "/m/bad.flac",
            "verdict": "AUTHENTIC",
            "score": 0,
            "md5_check": MISMATCH,
        },
        {
            "filename": "old.flac",
            "filepath": "/m/old.flac",
            "verdict": "AUTHENTIC",
            "score": 0,
            "md5_check": NOT_SET,
        },
    ]


def test_every_report_names_the_damaged_copy(tmp_path):
    import csv

    from flac_detective.reporting.csv_reporter import CSVReporter
    from flac_detective.reporting.html_reporter import HTMLReporter
    from flac_detective.reporting.text_reporter import TextReporter

    advanced = tmp_path / "a.txt"
    TextReporter(advanced=True).generate_report(_rows(), advanced)
    text = advanced.read_text(encoding="utf-8")
    assert "MD5 MISMATCH — DAMAGED COPIES (1; 1 verified, 1 without a checksum" in text
    assert "bad.flac" in text.split("MD5 MISMATCH")[1]

    easy = tmp_path / "e.txt"
    TextReporter(advanced=False).generate_report(_rows(), easy)
    plain = easy.read_text(encoding="utf-8")
    assert "1 need attention" in plain and "DAMAGED COPY — bad.flac" in plain

    sheet = tmp_path / "r.csv"
    CSVReporter().generate_report(_rows(), sheet)
    with open(sheet, encoding="utf-8", newline="") as f:
        states = {r["filename"]: r["md5_check"] for r in csv.DictReader(f)}
    assert states == {"ok.flac": VERIFIED, "bad.flac": MISMATCH, "old.flac": NOT_SET}

    page = tmp_path / "r.html"
    HTMLReporter().generate_report(_rows(), page)
    html = page.read_text(encoding="utf-8")
    assert html.count("MD5 mismatch</span>") == 2  # the summary card and the row badge


def test_no_mismatch_is_not_read_as_all_verified(tmp_path):
    from flac_detective.reporting.text_reporter import TextReporter

    out = tmp_path / "a.txt"
    TextReporter(advanced=True).generate_report([_rows()[0], _rows()[2]], out)
    assert "No MD5 mismatch (1 verified, 1 without a checksum, 0 not checked)." in out.read_text(
        encoding="utf-8"
    )
