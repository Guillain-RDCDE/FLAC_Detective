"""Spectral band replication: a high band that is a phase-locked copy of a lower one.

Every cutoff-shaped rule in this engine reads "energy up to 20 kHz" as "not
truncated". SBR breaks that story. HE-AAC (v1 and v2), mp3PRO and their relatives
code the lower part of the spectrum and rebuild the upper part from it: the
decoder takes complex QMF subbands from below the crossover, copies them up by a
fixed number of subbands, and only adjusts their envelope. The file arrives with
energy to the top of the band, energy that was never in the master. Issue #12's
HE-AAC v2 128 kbps transcode reads AUTHENTIC 0 for exactly that reason.

The copy is what gives it away. A copied subband keeps the phase evolution of its
source, so the high band and the band ``p`` subbands below it stay coherent in the
complex domain over time, after one sign correction for the shift. Natural music
does not do this: two partials in different subbands drift in phase against each
other unless their frequency difference happens to be an exact multiple of the
subband spacing, and the median over every high subband and every segment is
indifferent to the few that do. A drum hit is broadband, but its phases across
subbands are noise, not a copy.

    X      = 128-point STFT, hop 64: 64 subbands of fs/128 Hz, the QMF geometry
    coh(p) = median over (segment, high subband k) of
             |sum_t X[t, k] conj(X[t, k - p] (-1)^(p t))| / (|X[., k]| |X[., k - p]|)
    ratio  = max over p of coh(p)

High subbands are those from 5.5 kHz to 20 kHz (or 1 kHz under Nyquist); ``p``
runs from 6 to 40 subbands.

The reading is taken on the mono mix, where parametric stereo, which rebuilds left
and right from that mix, does not hide it.

Above 48 kHz the file is brought down to 44.1 kHz and to 48 kHz, and the higher
of the two readings is kept (v2.5.0). The subbands are fs/128 wide, so the
geometry only matches an SBR decoder's QMF bank at the rate the decoder output:
HE-AAC as encoded in practice stops at 48 kHz, and a hi-res file that holds SBR
is a decode resampled upward, whose copy is a whole number of subbands only at
the decoder's own rate, 44.1 or 48 kHz, which the file does not say. Read at
192 kHz instead, each subband is 1.5 kHz wide, and on a quiet recording the
"high band" holds nothing but the leakage of the low notes, phase-locked across
subbands as the four-sine chord below is. A purchased 24/192 solo-piano album
read 0.57-0.86 on all 26 of its tracks there, and 0.07-0.09 on the same audio at
44.1 and 48 kHz (``ml/exchange/HIRES_RULES_REGISTRATION_2026-10-13.md``).

It abstains when the high band holds no content at all: when not one of its
(segment, subband) cells is within 50 dB of its segment's strongest subband, the
band is the leakage of lower tones, phase-locked across subbands, and a four-sine
chord read 0.713 there. Two broader repairs were measured and refused by their own
registered criteria (issue #12 registration, amendments 1-3): a floor that dropped
quiet cells from the median lifted a labelled genuine recording to 0.470, and a
"half the band populated" gate silenced 11 of 40 HE-AAC v2 files, whose rebuilt
band stops well under 20 kHz.
"""

from __future__ import annotations

from math import gcd

import numpy as np

QMF_BANDS = 64
STFT_SIZE = 2 * QMF_BANDS
STFT_HOP = QMF_BANDS
SEGMENT_FRAMES = 256
N_SEGMENTS = 32
SHIFT_RANGE = (6, 41)
HIGH_BAND_HZ = (5500.0, 20000.0)
MIN_ENERGY = 1e-6
LIVE_FLOOR_DB = -50.0
# Above this rate the QMF geometry is read at the decoder rates instead.
READ_RATE_MAX = 48000
DECODER_RATES = (44100, 48000)


def _brought_down(mono: np.ndarray, sample_rate: int, target: int) -> np.ndarray:
    from scipy.signal import resample_poly

    g = gcd(int(sample_rate), target)
    down = resample_poly(np.asarray(mono, dtype=np.float64), target // g, int(sample_rate) // g)
    return np.asarray(down, dtype=np.float64)


def replication_coherence(mono: np.ndarray, sample_rate: int) -> tuple[float, int]:
    """Return ``(coherence, shift_in_subbands)``; ``(nan, -1)`` when it cannot be read.

    Above ``READ_RATE_MAX``: the higher reading at the two ``DECODER_RATES``.
    """
    if sample_rate <= READ_RATE_MAX:
        return _coherence_at(mono, sample_rate)
    best = (float("nan"), -1)
    for target in DECODER_RATES:
        reading = _coherence_at(_brought_down(mono, sample_rate, target), target)
        if np.isfinite(reading[0]) and not (np.isfinite(best[0]) and best[0] >= reading[0]):
            best = reading
    return best


def _coherence_at(mono: np.ndarray, sample_rate: int) -> tuple[float, int]:
    """The reading itself, at ``sample_rate`` as given."""
    x = np.asarray(mono, dtype=np.float32)
    window = np.hanning(STFT_SIZE).astype(np.float32)
    total = (len(x) - STFT_SIZE) // STFT_HOP
    if total < SEGMENT_FRAMES * 4:
        return float("nan"), -1
    starts = np.linspace(
        0, total - SEGMENT_FRAMES, min(N_SEGMENTS, total // SEGMENT_FRAMES)
    ).astype(int)
    frames = (starts[:, None] + np.arange(SEGMENT_FRAMES)[None, :]).ravel()
    index = frames[:, None] * STFT_HOP + np.arange(STFT_SIZE)[None, :]
    spec = np.fft.rfft(x[index] * window[None, :], axis=1)[:, :QMF_BANDS].astype(np.complex64)
    spec = spec.reshape(len(starts), SEGMENT_FRAMES, QMF_BANDS)
    energy = np.sum(np.abs(spec) ** 2, axis=1)
    strongest = np.max(energy, axis=1, keepdims=True)

    width = sample_rate / STFT_SIZE
    k_lo = int(HIGH_BAND_HZ[0] / width)
    k_hi = int(min(HIGH_BAND_HZ[1], sample_rate / 2 - 1000) / width)
    if k_hi <= k_lo:
        return float("nan"), -1
    if not np.any(energy[:, k_lo:k_hi] > strongest * 10 ** (LIVE_FLOOR_DB / 10)):
        return float("nan"), -1
    # One subband after the other in memory, each as (segment, frame): the
    # layout the subbands of a shift were gathered in, so every sum below adds
    # the same frames in the same order as when each shift gathered its own.
    by_band = np.ascontiguousarray(spec.transpose(2, 0, 1))
    # The energy of a subband does not depend on the shift it is paired at, and
    # the alternating sign of an odd shift changes no magnitude: the two
    # energies of every shift are rows of this one.
    band_energy = np.sum(np.abs(by_band) ** 2, axis=2)
    best = (float("nan"), -1)
    for shift in range(*SHIFT_RANGE):
        first = max(k_lo, shift + 2)
        if first >= k_hi:
            continue
        # The sign of an odd shift goes on the products instead of the low
        # band: the same negation, of the same numbers.
        products = by_band[first:k_hi] * np.conj(by_band[first - shift : k_hi - shift])
        if shift % 2:
            np.negative(products[:, :, 1::2], out=products[:, :, 1::2])
        e_high = band_energy[first:k_hi]
        e_low = band_energy[first - shift : k_hi - shift]
        coherence = np.abs(np.sum(products, axis=2)) / (np.sqrt(e_high * e_low) + 1e-20)
        live = e_high > MIN_ENERGY
        if not live.any():
            continue
        value = float(np.median(coherence[live]))
        if not np.isfinite(best[0]) or value > best[0]:
            best = (value, shift)
    return best


# --- 2.7.0: the envelope of the copy ------------------------------------------
#
# The coherence above reads the phase a copy keeps. HE-AAC v1 at 64 kbps defeats
# it on most files (issue #12 registration: 6 of 40 caught): the decoder's
# envelope adjustment, noise floor and added sinusoids leave too little of the
# copied phase in the median. The copy keeps something else: the time course of
# its energy. Within one envelope period the rebuilt subband rises and falls
# with the subband it was copied from, so the log-energy trajectories of the two
# correlate, at the one shift the decoder used, once the envelope every subband
# shares (a drum hit, a fade) is taken out. Natural partials in two subbands
# share that common envelope and little else. (After FLAC Verifier's SBR
# detector, which correlates magnitude trajectories across a 3.5-9.5 kHz shift;
# reimplemented from the description, no code shared.)
#
#     L[t, k] = 10 log10 |X[t, k]|^2, minus its median over subbands at t
#     Z       = L standardised over t, per segment and subband
#     r(k, p) = mean_t Z[t, k] Z[t, k - p]          (one segment)
#     traj(p)  = median over live (segment, k) of r(k, p), p from 3.5 to 9.5 kHz
#     sharp(p) = traj(p) - (traj(p - 2) + traj(p + 2)) / 2
#     trajectory = max sharp, minus the largest sharp more than 2 shifts from it
#
# The sharpness of a peak, not its height. A copy lifts ONE shift (and, through
# the STFT's leakage, its two neighbours): on the development HE-AAC v1 files
# traj reads +0.14 at the copy's shift, +0.08 and +0.07 beside it, and 0.00 and
# -0.03 two subbands away. Natural music reads a smooth curve, highest at the
# smallest shift (subbands close in frequency share more), and a 78 rpm transfer
# whose high band is surface noise reads 0.1 at every shift: as high as the
# copy, and as flat. And the copy's peak is the ONLY one: a synthesiser rich in
# evenly spaced partials (DJ Katapila, *Trotro instrumental*, labelled genuine)
# reads a curve that oscillates, peaks 7 shifts apart each as sharp as a copy's
# (0.15 / 0.17); the runner-up peak is subtracted. A shift enters only with
# MIN_TRAJECTORY_CELLS live cells:
# on a recording whose high band is nearly empty, a median over a handful of
# cells jumps by 0.3 from one shift to the next.
#
# Same STFT geometry, segments, high band and live floor as the coherence.

TRAJECTORY_SHIFT_HZ = (3500.0, 9500.0)
TRAJECTORY_NEIGHBOUR = 2
MIN_TRAJECTORY_CELLS = 128


def replication_trajectory(mono: np.ndarray, sample_rate: int) -> tuple[float, int]:
    """Return ``(trajectory_contrast, shift_in_subbands)``; ``(nan, -1)`` if unreadable.

    Above ``READ_RATE_MAX``: the higher reading at the two ``DECODER_RATES``.
    """
    if sample_rate <= READ_RATE_MAX:
        return _sharpest_peak(trajectory_curve(mono, sample_rate))
    best = (float("nan"), -1)
    for target in DECODER_RATES:
        curve = trajectory_curve(_brought_down(mono, sample_rate, target), target)
        reading = _sharpest_peak(curve)
        if np.isfinite(reading[0]) and not (np.isfinite(best[0]) and best[0] >= reading[0]):
            best = reading
    return best


def _sharpest_peak(curve: dict[int, float]) -> tuple[float, int]:
    """The sharpest peak of ``traj`` less the sharpest one elsewhere, and its shift."""
    d = TRAJECTORY_NEIGHBOUR
    sharp = {
        shift: value - (curve[shift - d] + curve[shift + d]) / 2
        for shift, value in curve.items()
        if shift - d in curve and shift + d in curve
    }
    if len(sharp) < 2 * d + 2:
        return float("nan"), -1
    peak = max(sharp, key=lambda s: sharp[s])
    elsewhere = [v for s, v in sharp.items() if abs(s - peak) > d]
    if not elsewhere:
        return float("nan"), -1
    return float(sharp[peak] - max(elsewhere)), peak


def trajectory_curve(mono: np.ndarray, sample_rate: int) -> dict[int, float]:
    """``traj(p)`` for every shift ``p`` that has live cells, at ``sample_rate`` as given."""
    x = np.asarray(mono, dtype=np.float32)
    window = np.hanning(STFT_SIZE).astype(np.float32)
    total = (len(x) - STFT_SIZE) // STFT_HOP
    if total < SEGMENT_FRAMES * 4:
        return {}
    starts = np.linspace(
        0, total - SEGMENT_FRAMES, min(N_SEGMENTS, total // SEGMENT_FRAMES)
    ).astype(int)
    width = sample_rate / STFT_SIZE
    k_lo = int(HIGH_BAND_HZ[0] / width)
    k_hi = int(min(HIGH_BAND_HZ[1], sample_rate / 2 - 1000) / width)
    p_lo = round(TRAJECTORY_SHIFT_HZ[0] / width)
    p_hi = round(TRAJECTORY_SHIFT_HZ[1] / width)
    if k_hi <= k_lo:
        return {}

    cells: dict[int, list[np.ndarray]] = {p: [] for p in range(p_lo, p_hi + 1)}
    for start in starts:
        index = (start + np.arange(SEGMENT_FRAMES))[:, None] * STFT_HOP + np.arange(STFT_SIZE)
        power = np.abs(np.fft.rfft(x[index] * window, axis=1)[:, :QMF_BANDS]) ** 2
        energy = power.sum(axis=0)
        live = energy > energy.max() * 10 ** (LIVE_FLOOR_DB / 10)
        level = 10 * np.log10(power + 1e-12)
        level -= np.median(level[:, 2:], axis=1, keepdims=True)
        level -= level.mean(axis=0)
        z = level / (level.std(axis=0) + 1e-9)
        for shift in cells:
            ks = np.arange(max(k_lo, shift + 2), k_hi)
            ks = ks[live[ks] & live[ks - shift]]
            if ks.size:
                cells[shift].append((z[:, ks] * z[:, ks - shift]).mean(axis=0))
    curve = {}
    for shift, parts in cells.items():
        values = np.concatenate(parts) if parts else np.zeros(0)
        if values.size >= MIN_TRAJECTORY_CELLS:
            curve[shift] = float(np.median(values))
    return curve
