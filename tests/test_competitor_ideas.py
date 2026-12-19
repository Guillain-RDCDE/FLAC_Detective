"""2.7.0 readings: AC-3 / E-AC-3 and WMA grids, the SBR trajectory, the 24-bit lattice.

Pinned here, on synthetic signals (no encoder needed in CI):

* a toy MDCT coder (KBD-512 at hop 256, or sine-4096 at hop 2048) that zeroes
  the weak coefficients leaves holes that the matching reading finds, and only
  that one; untouched audio reads near the null of 1.0;
* a high band rebuilt as a copy of the low band shifted by a whole number of QMF
  bands gives a sharp trajectory peak at that shift; music without one does not;
* a 16-bit signal scaled by a gain and stored in 24 bits sits on a lattice
  whose step is not a power of two; a 16-bit signal with a few LSB of dither
  sits within 12 LSB of the 16-bit grid; real 24-bit noise does neither;
* the rules' wiring: the readings are reported in the details, and a reading
  that crosses a bar scores at the strongest tier reached.
"""

from __future__ import annotations

import math
from functools import cache

import numpy as np
import pytest
from scipy.signal import butter, hilbert, sosfiltfilt

from flac_detective.analysis.new_scoring.codec_grids import (
    AC3_BLOCK,
    AC3_KBD_ALPHA,
    WMA_BLOCK,
    ac3_ratio,
    kbd_window,
    sine_window,
    wma_ratio,
)
from flac_detective.analysis.new_scoring.rules import mdct_alignment, sbr_replication
from flac_detective.analysis.new_scoring.sbr import (
    _sharpest_peak,
    replication_trajectory,
    trajectory_curve,
)
from flac_detective.analysis.quality import NEAR_GRID_SHARE_BAR, lattice_reading

SR = 44100


@cache
def _music(seconds: float = 12.0, seed: int = 5) -> np.ndarray:
    """Pink-ish stereo noise with a slow envelope: dense enough that holes are rare."""
    rng = np.random.default_rng(seed)
    n = int(SR * seconds)
    f = np.fft.rfftfreq(n, 1 / SR)
    shape = 1 / np.sqrt(np.maximum(f, 50) / 50)
    chans = []
    for _ in range(2):
        x = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * shape, n)
        x *= 0.5 + 0.5 * np.abs(np.sin(2 * np.pi * 0.7 * np.arange(n) / SR))
        chans.append(x / np.abs(x).max() * 0.5)
    out = np.stack(chans, axis=1).astype(np.float32)
    out.setflags(write=False)
    return out


def _basis(length: int) -> np.ndarray:
    half = length // 2
    n = np.arange(length)
    k = np.arange(half)
    return np.cos(np.pi / half * (n[None, :] + 0.5 + half / 2) * (k[:, None] + 0.5))


@cache
def _toy_coded(length: int, kind: str, offset: int = 101, keep: float = 0.3) -> np.ndarray:
    """MDCT at hop length/2 from ``offset``, keep the strongest ``keep`` share per frame."""
    window = (kbd_window(length, AC3_KBD_ALPHA) if kind == "kbd" else sine_window(length)).astype(
        np.float64
    )
    basis = _basis(length)
    hop = length // 2
    src = _music().astype(np.float64)
    out = np.zeros_like(src)
    for ch in range(src.shape[1]):
        x = src[:, ch]
        for start in range(offset, len(x) - length, hop):
            coefs = basis @ (x[start : start + length] * window)
            floor = np.quantile(np.abs(coefs), 1 - keep)
            coefs[np.abs(coefs) < floor] = 0.0
            out[start : start + length, ch] += window * (basis.T @ coefs) * (2 / hop)
    out[: offset + length] = 0.0
    out[-2 * length :] = 0.0
    result = out.astype(np.float32)
    result.setflags(write=False)
    return result


class TestCodecGrids:
    def test_the_windows_are_princen_bradley(self):
        for window in (kbd_window(AC3_BLOCK, AC3_KBD_ALPHA), sine_window(WMA_BLOCK)):
            half = len(window) // 2
            np.testing.assert_allclose(window[:half] ** 2 + window[half:] ** 2, 1.0, atol=1e-5)

    def test_an_ac3_like_coder_shows_its_grid(self):
        ratio, residue = ac3_ratio(_toy_coded(AC3_BLOCK, "kbd"), SR)
        assert ratio > 3.0
        assert residue == 101 % (AC3_BLOCK // 2)

    def test_a_wma_like_coder_shows_its_grid(self):
        ratio, residue = wma_ratio(_toy_coded(WMA_BLOCK, "sine"), SR)
        assert ratio > 3.0
        assert residue == 101 % (WMA_BLOCK // 2)

    def test_untouched_audio_reads_near_the_null(self):
        assert ac3_ratio(_music(), SR)[0] < 1.6
        assert wma_ratio(_music(), SR)[0] < 1.6

    def test_each_reading_ignores_the_other_grid(self):
        assert wma_ratio(_toy_coded(AC3_BLOCK, "kbd"), SR)[0] < 1.6

    def test_too_short_is_nan(self):
        assert math.isnan(ac3_ratio(np.zeros((300, 2), np.float32), SR)[0])
        assert math.isnan(wma_ratio(np.zeros((3000, 2), np.float32), SR)[0])

    def test_neither_is_read_above_48k(self):
        coded = _toy_coded(AC3_BLOCK, "kbd")
        assert math.isnan(ac3_ratio(coded, 96000)[0])
        assert math.isnan(wma_ratio(_toy_coded(WMA_BLOCK, "sine"), 192000)[0])
        assert ac3_ratio(coded, 48000)[0] > 3.0

    def test_mono_is_read(self):
        ratio, _ = ac3_ratio(np.ascontiguousarray(_toy_coded(AC3_BLOCK, "kbd")[:, 0]), SR)
        assert ratio > 3.0


@cache
def _replicated(shift_bands: int = 22, seconds: float = 12.0) -> np.ndarray:
    """Low band kept, high band rebuilt as a copy shifted up by whole QMF bands."""
    mono = _music(seconds)[:, 0].astype(np.float64)
    low = sosfiltfilt(butter(8, 9000, "lowpass", fs=SR, output="sos"), mono)
    source = sosfiltfilt(butter(8, [2500, 9000], "bandpass", fs=SR, output="sos"), mono)
    shift_hz = shift_bands * SR / 128
    t = np.arange(len(mono)) / SR
    copy = np.real(hilbert(source) * np.exp(2j * np.pi * shift_hz * t))
    out = low + copy * (0.4 + 0.2 * np.sin(2 * np.pi * 1.3 * t))
    return out.astype(np.float32)


class TestTrajectory:
    def test_a_shifted_copy_peaks_at_its_shift(self):
        stat, shift = replication_trajectory(_replicated(), SR)
        assert stat > 0.05
        assert shift == 22

    def test_music_without_a_copy_is_flat(self):
        stat, _ = replication_trajectory(_music()[:, 0], SR)
        assert stat < 0.03

    def test_a_flat_high_curve_has_no_sharp_peak(self):
        assert _sharpest_peak({p: 0.3 for p in range(10, 40)})[0] == pytest.approx(0.0)

    def test_a_lone_spike_wins_over_its_runner_up(self):
        curve = {p: 0.0 for p in range(10, 40)}
        curve[25] = 0.2
        curve[12] = 0.05
        stat, shift = _sharpest_peak(curve)
        assert shift == 25
        assert stat == pytest.approx(0.15)

    def test_too_few_shifts_cannot_be_read(self):
        assert math.isnan(_sharpest_peak({1: 0.1, 2: 0.2})[0])

    def test_silence_has_no_curve(self):
        assert trajectory_curve(np.zeros(SR * 6, np.float32), SR) == {}


def _q24(x: np.ndarray) -> np.ndarray:
    return np.clip(np.round(x), -(1 << 23), (1 << 23) - 1).astype(np.int64)


@cache
def _sixteen_bit(seed: int = 11) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return np.round(rng.standard_normal(200_000) * 6000).astype(np.int64)


class TestLattice:
    def test_padding_sits_exactly_on_the_grid(self):
        assert lattice_reading(_sixteen_bit() * 256)["near_grid_share"] == pytest.approx(1.0)

    @pytest.mark.parametrize("gain", [0.89, 1.12, 0.71])
    def test_a_gain_leaves_a_lattice_off_the_powers_of_two(self, gain):
        reading = lattice_reading(_q24(_sixteen_bit() * 256 * gain))
        assert reading["lattice_step"] == pytest.approx(256 * gain, abs=2)

    def test_a_few_lsb_of_dither_stay_near_the_grid(self):
        rng = np.random.default_rng(3)
        dithered = _sixteen_bit() * 256 + rng.integers(-4, 5, _sixteen_bit().size)
        reading = lattice_reading(_q24(dithered))
        assert reading["near_grid_share"] >= NEAR_GRID_SHARE_BAR
        assert math.isnan(reading["lattice_step"])

    def test_genuine_24_bit_noise_reads_neither(self):
        rng = np.random.default_rng(4)
        reading = lattice_reading(_q24(rng.standard_normal(200_000) * 6000 * 256))
        assert reading["near_grid_share"] < 0.5
        assert math.isnan(reading["lattice_step"])

    def test_too_quiet_cannot_be_read(self):
        reading = lattice_reading(np.zeros(100_000, np.int64))
        assert math.isnan(reading["near_grid_share"])


class TestWiring:
    def test_rule_13_reports_the_new_readings(self):
        _, _, details = mdct_alignment.apply_rule_13_mdct_alignment(
            "x", 20000.0, _toy_coded(AC3_BLOCK, "kbd"), SR
        )
        assert details["ac3_ratio"] > 3.0
        assert "wma_ratio" not in details

    def test_an_ac3_reading_over_hard_scores_hard(self, monkeypatch):
        monkeypatch.setattr(mdct_alignment, "AC3_REVIEW", 2.0)
        monkeypatch.setattr(mdct_alignment, "AC3_HARD", 3.0)
        score, reasons, _ = mdct_alignment.apply_rule_13_mdct_alignment(
            "x", 20000.0, _toy_coded(AC3_BLOCK, "kbd"), SR
        )
        assert score == mdct_alignment.SCORE_HARD
        assert any("AC-3" in r for r in reasons)

    def test_rule_17_reports_the_trajectory(self):
        audio = np.stack([_replicated(), _replicated()], axis=1)
        _, _, details = sbr_replication.apply_rule_17_sbr_replication("x", 20000.0, audio, SR)
        assert "sbr_trajectory" in details
