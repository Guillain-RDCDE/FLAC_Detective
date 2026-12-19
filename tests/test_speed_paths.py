"""The 2.7.0 speed work changes how the numbers are computed, never which numbers.

Each faster path is pinned against the slow one it replaced: same values,
same blocks, same windows.
"""

from __future__ import annotations

import os

import numpy as np
import pytest
import soundfile as sf
from scipy.ndimage import median_filter

from flac_detective.analysis import window_cache
from flac_detective.analysis.audio_cache import AudioCache
from flac_detective.analysis.new_scoring.audio_loader import sf_blocks
from flac_detective.analysis.new_scoring.rowfilter import row_median
from flac_detective.cli.pool import _THREAD_POOL_VARIABLES, single_threaded_workers

# ---------------------------------------------------------------- row median


@pytest.mark.parametrize("seed", range(40))
def test_row_median_is_the_2d_filter_bit_for_bit(seed):
    rng = np.random.default_rng(seed)
    rows = int(rng.integers(1, 40))
    cols = int(rng.integers(1, 300))
    size = int(rng.integers(1, 80))
    dtype = (np.float32, np.float64)[seed % 2]
    values = rng.standard_normal((rows, cols)).astype(dtype)
    if seed % 5 == 0:
        values = np.round(values, 1)  # ties
    expected = median_filter(values, size=(1, size), mode="nearest")
    got = row_median(values, size)
    assert got.dtype == expected.dtype
    assert got.flags["C_CONTIGUOUS"]
    np.testing.assert_array_equal(got, expected)


def test_row_median_falls_back_where_it_cannot_concatenate():
    values = np.array([[1.0, np.nan, 3.0, 2.0], [np.inf, 1.0, 0.0, 5.0]])
    np.testing.assert_array_equal(
        row_median(values, 3), median_filter(values, size=(1, 3), mode="nearest")
    )


# ----------------------------------------------------------------- sf_blocks


def _reference_blocks(path, blocksize):
    """The old reader: reopen and seek for every block."""
    total = sf.info(path).frames
    frame = 0
    while frame < total:
        with sf.SoundFile(path) as f:
            f.seek(frame)
            chunk = f.read(blocksize, dtype="float32")
        if len(chunk) == 0:
            break
        frame += len(chunk)
        yield chunk


def test_sf_blocks_reads_the_same_blocks_through_one_handle(tmp_path):
    rng = np.random.default_rng(1)
    path = tmp_path / "a.flac"
    sf.write(path, rng.uniform(-0.5, 0.5, (100_003, 2)), 44100, subtype="PCM_16")
    new = list(sf_blocks(str(path), blocksize=16384))
    old = list(_reference_blocks(str(path), 16384))
    assert len(new) == len(old) == 7
    for a, b in zip(new, old, strict=True):
        np.testing.assert_array_equal(a, b)


def test_sf_blocks_closes_its_handle_when_the_caller_stops_early(tmp_path, monkeypatch):
    path = tmp_path / "b.flac"
    sf.write(path, np.zeros((50_000, 1)), 44100, subtype="PCM_16")
    opened = []
    real = sf.SoundFile

    def tracking(*args, **kwargs):
        handle = real(*args, **kwargs)
        opened.append(handle)
        return handle

    monkeypatch.setattr(sf, "SoundFile", tracking)
    gen = sf_blocks(str(path), blocksize=1024)
    next(gen)
    gen.close()
    # sf.info opens (and closes) one handle of its own; the reader opens one.
    assert len(opened) <= 2 and all(h.closed for h in opened)


# --------------------------------------------------------------- audio cache


def test_complete_audio_is_only_handed_out_once_decoded(tmp_path):
    path = tmp_path / "c.flac"
    sf.write(path, np.zeros((4410, 2)), 44100, subtype="PCM_16")
    cache = AudioCache(path)
    assert cache.complete_audio_if_loaded() is None  # never decodes on its own
    data, rate = cache.get_full_audio()
    loaded = cache.complete_audio_if_loaded()
    assert loaded is not None and loaded[0] is data and loaded[1] == rate
    cache.clear()
    assert cache.complete_audio_if_loaded() is None


# -------------------------------------------------------------- window cache


def test_windows_are_the_ones_computed_without_the_cache():
    from scipy import signal

    window_cache._window_cache.clear()
    np.testing.assert_array_equal(window_cache.get_hann_window(2048), signal.windows.hann(2048))
    np.testing.assert_array_equal(window_cache.get_hanning_window(777), np.hanning(777))


def test_the_window_cache_stays_bounded(monkeypatch):
    monkeypatch.setattr(window_cache, "MAX_CACHED_BYTES", 64 * 1024)
    window_cache._window_cache.clear()
    for size in range(1000, 1000 + 400):
        window_cache.get_hann_window(size)
    held = sum(w.nbytes for w in window_cache._window_cache.values())
    assert held <= 64 * 1024
    window_cache._window_cache.clear()


def test_one_off_window_sizes_are_not_kept():
    window_cache._window_cache.clear()
    window_cache.get_hanning_window(12_345)
    assert 12_345 not in window_cache._window_cache


# ----------------------------------------------------------- worker threads


def test_workers_are_made_single_threaded_and_the_parent_restored(monkeypatch):
    for name in _THREAD_POOL_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("OMP_NUM_THREADS", "3")  # the user's choice
    with single_threaded_workers():
        assert os.environ["OMP_NUM_THREADS"] == "3"
        for name in _THREAD_POOL_VARIABLES:
            if name != "OMP_NUM_THREADS":
                assert os.environ[name] == "1"
    assert os.environ["OMP_NUM_THREADS"] == "3"
    for name in _THREAD_POOL_VARIABLES:
        if name != "OMP_NUM_THREADS":
            assert name not in os.environ
