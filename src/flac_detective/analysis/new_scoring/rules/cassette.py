"""Cassette audio source detection (Rule 11)."""

import logging
import math
from typing import Any, cast

import numpy as np
import soundfile as sf
from scipy import signal

from ...mono import mono_mix
from ..audio_loader import load_audio_segment
from .spectral import floor_is_digital_silence

logger = logging.getLogger(__name__)


def bandpass_filter(
    data: np.ndarray, lowcut: float, highcut: float, fs: int, order: int = 5
) -> np.ndarray:
    """Apply a bandpass filter to the data."""
    sos = signal.butter(order, [lowcut, highcut], btype="bandpass", fs=fs, output="sos")
    return cast(np.ndarray, signal.sosfilt(sos, data))


def _segment_in_memory(
    audio_data: object | None, info: Any, start_sec: float, duration_sec: float
) -> np.ndarray | None:
    """The frames ``load_audio_segment`` would read, taken from a complete decode.

    None unless ``audio_data`` is the whole file as ``(frames, channels)``
    float64, the dtype the file is read at.
    """
    if (
        not isinstance(audio_data, np.ndarray)
        or audio_data.dtype != np.float64
        or audio_data.shape != (info.frames, info.channels)
    ):
        return None
    start = int(start_sec * info.samplerate)
    segment: np.ndarray = audio_data[start : start + int(duration_sec * info.samplerate)]
    return segment


def apply_rule_11_cassette_detection(  # noqa: C901
    file_path: str,
    cutoff_freq: float,
    cutoff_std: float,
    sample_rate: int,
    audio_data: object | None = None,
    floor_above_db: float = float("nan"),
) -> tuple[int, list[str]]:
    """Apply Rule 11: Cassette Audio Source Detection.

    Detects if the file originates from a cassette tape by analyzing a
    30-second segment from the middle of the file (MEMORY OPTIMIZED).
    This approach avoids loading the entire file into memory.

    IMPORTANT — the returned score is EVIDENCE OF BEING A CASSETTE, not evidence
    of being fake. It must never be added to the transcode score. It was, until
    v1.8, and the audit caught it: Rule 11 measured AUC 0.321, meaning it handed
    *more* points to genuine files than to transcodes (+18.3 vs +11.2 on
    average). A genuine analog transfer was being pushed toward conviction for
    the crime of sounding like an analog transfer. The caller now reads this
    score as a signal and converts it into protection (a negative bonus) or
    nothing at all.

    Args:
        file_path: Path to the FLAC file.
        cutoff_freq: Detected cutoff frequency in Hz.
        cutoff_std: Standard deviation of cutoff frequency.
        sample_rate: Sample rate in Hz.
        audio_data: The file's complete decode, when the pipeline holds it:
            the 30 seconds are cut from it instead of being read again.
        floor_above_db: What is left above the edge, from the spectrum reader
            (NaN when unknown). At or under ``DEEP_FLOOR_DB`` the band is
            digital silence and test 11A credits no hiss.

    Returns:
        Tuple of (cassette_score, list_of_reasons)
        cassette_score: 0-70 (higher = more likely a genuine cassette transfer)
    """
    cassette_score = 0
    reasons: list[str] = []

    if cutoff_freq >= 19000:
        logger.debug(f"RULE 11: Skipped (cutoff {cutoff_freq:.0f} >= 19000)")
        return 0, reasons

    try:
        info = sf.info(file_path)
        duration = info.duration
        sr = info.samplerate

        # MEMORY OPTIMIZATION: Reduced from 60s to 30s
        segment_duration = 30.0
        start_sec = max(0, (duration - segment_duration) / 2)
        actual_duration = min(segment_duration, duration)

        # The same frames, cut from the decode in hand when it is the whole
        # file; read from the file otherwise, as always.
        audio = _segment_in_memory(audio_data, info, start_sec, actual_duration)
        if audio is None:
            audio, _sr_loaded = load_audio_segment(
                file_path, start_sec=start_sec, duration_sec=actual_duration
            )

        if audio is None:
            logger.error("RULE 11: Failed to load the audio segment for analysis.")
            return 0, reasons

        if audio.ndim > 1:
            audio = mono_mix(audio)

        # TEST 11A: Constant Tape Hiss
        if cutoff_freq < 16000:
            noise_band_freq = (cutoff_freq + 1000, 18000)
        else:
            noise_band_freq = (cutoff_freq + 500, min(20000, sr / 2 - 100))

        # No hiss over digital silence (v1.19.1). The band starts 500 Hz above
        # the edge, inside the lower skirt of the 5th-order filter below, so on
        # a loud master the music just under a codec wall leaks through it and
        # reads as "hiss": a 128 kbps transcode with a 53 dB wall read -52.3 dB
        # through the filter where the true power of the band is -98.4 dB, and
        # collected the cassette protection with Rule 1 disabled. Tape hiss is
        # broadband; a cassette chain cannot leave digital silence above its
        # edge. The depth instrument that already overrides Rule 1's gates says
        # when the band is silent, and then there is no hiss to credit.
        # See ml/exchange/HISS_OVER_SILENCE_REGISTRATION_2026-09-30.md.
        if floor_is_digital_silence(floor_above_db, cutoff_freq):
            reasons.append(
                f"R11A: no tape hiss — the band above {cutoff_freq:.0f} Hz is digital "
                f"silence ({floor_above_db:.0f} dB), which a cassette cannot leave"
            )
            logger.info(
                f"RULE 11A: Skipped (floor above the edge {floor_above_db:.1f} dB is "
                f"digital silence: no hiss over silence)"
            )
        elif noise_band_freq[1] <= noise_band_freq[0]:
            logger.debug("RULE 11: Skipped 11A (invalid noise band)")
        else:
            noise_signal = bandpass_filter(audio, noise_band_freq[0], noise_band_freq[1], sr)
            noise_energy_db = 20 * np.log10(np.std(noise_signal) + 1e-10)

            # Noise present, and enough data for correlation: check its texture
            # is random (no MP3 pattern).
            if noise_energy_db > -55 and len(noise_signal) > 200:
                try:
                    # Check variation to avoid Div/0
                    std_check = np.std(noise_signal)
                    if std_check < 1e-6:
                        autocorr = 0.0
                    else:
                        autocorr = np.corrcoef(noise_signal[:-100], noise_signal[100:])[0, 1]
                        if np.isnan(autocorr):
                            autocorr = 0.0
                except Exception:
                    autocorr = 0.0

                if abs(autocorr) < 0.2:  # White/Pink noise (Random)
                    cassette_score += 30
                    reasons.append(
                        f"R11A: Tape hiss detected ({noise_energy_db:.1f} dB, random) (likely cassette)"
                    )
                    logger.info(f"RULE 11A: Tape hiss detected ({noise_energy_db:.1f} dB, random)")

        # TEST 11B: Progressive Roll-off
        # ================================
        # Measure freq response 12-18 kHz. The slope below reads the two ends
        # of the band only, so only those two are filtered: the eighteen
        # points in between were computed and never read.
        freqs = np.linspace(12000, 18000, 20)[[0, -1]]
        response = []

        for freq in freqs:
            # Ensure within Nyquist
            if freq + 250 < sr / 2:
                band_signal = bandpass_filter(audio, freq - 250, freq + 250, sr)
                energy = np.std(band_signal)
                response.append(20 * np.log10(energy + 1e-10))
            else:
                response.append(-100)  # Effectively silence

        # Calculate slope (dB/kHz) if we have enough points
        if len(response) > 1:
            slope = (response[-1] - response[0]) / 6  # 6 kHz span

            if -6 < slope < -3:  # Natural progressive roll-off
                cassette_score += 20
                reasons.append(
                    f"R11B: Natural cassette roll-off ({slope:.1f} dB/kHz) (likely cassette)"
                )
                logger.info(f"RULE 11B: Natural cassette roll-off ({slope:.1f} dB/kHz)")
            elif slope < -10:  # Sharp cut
                cassette_score -= 20
                reasons.append(f"R11B: Sharp digital cut ({slope:.1f} dB/kHz) (likely digital)")
                logger.info(f"RULE 11B: Sharp digital cut ({slope:.1f} dB/kHz)")

        # TEST 11C — REMOVED in v1.8.
        # It read Rule 9C's MP3-noise-pattern flag and awarded +15 whenever no
        # pattern was found. Rule 9C measured AUC 0.497 (chance) and returned 0
        # for 118 of 120 files in an earlier feature study, so 11C was a constant
        # +15 dressed up as evidence. Rule 9 is gone; 11C goes with it, and the
        # cassette threshold below drops by the same 15 points so that every
        # other test keeps exactly the weight it had.

        # TEST 11D: Cutoff Modulation (wow/flutter)
        # ===========================================
        # Read on the reporting grid, not in raw Hz. ``detect_cutoff`` returns
        # slice boundaries, so every cutoff is quantised to a 250 Hz cell and,
        # with the three windows ``analyze_spectrum`` samples, the reachable
        # values of the wander below 300 Hz are exactly 0.0 (one cell), 117.9
        # (one window one cell away), 204.1 (three cells) and 235.7 (one window
        # two cells away). Two consequences, both repaired in v1.13.1:
        #
        #   * the old lower bound of 50 Hz let 117.9 — the SMALLEST possible
        #     non-zero value of a quantised statistic — earn +15 as "natural
        #     cutoff variation (wow/flutter)". One grid cell is not tape
        #     flutter. The bound is now CUTOFF_VARIANCE_THRESHOLD, the figure
        #     Rule 1's gate A already uses as "the smallest round figure above
        #     the one-cell wander" (ml/r1_gates_repricing.py). Two rules reading
        #     one statistic now share one idea of what its quantum means.
        #   * the old 30-50 Hz "neutral zone" was unreachable. Nothing can land
        #     there. It is gone rather than left looking calibrated.
        #
        # And NaN — the wander was not computable, one window only — contributes
        # NOTHING. Not +15, not -10. See spectrum.cutoff_wander: returning 0.0
        # there made every file of 90 s or less read as "suspect digital" for
        # -10, which is exactly enough to deny a roll-off-only file (11B alone,
        # 20 points) the -40 cassette protection. An absence, scored, toward
        # conviction.
        # The "very stable, suspect digital" -10 is GONE, and CASSETTE_THRESHOLD
        # rose by the same 10 so every other test keeps exactly the weight it
        # had — the same move v1.8 made when 11C was removed. Two reasons, one
        # of principle and one measured:
        #
        #   * on a 250 Hz grid, "std < 30" means "the windows landed in one
        #     cell", which is the ordinary case for genuine and transcode alike.
        #     It never separated anything; it applied a near-constant -10.
        #   * removing it WITHOUT compensating was measured first, on 132 files
        #     (74 movers + 58 controls, ml/r11d_absence_pass.py): 44 transcodes
        #     lost their conviction against a registered bound of 5, because
        #     roll-off-only files (11B alone, 20 points) started clearing a gate
        #     of 15 and collecting -40 with Rule 1 disabled. The phantom had
        #     been absorbed into the calibration. A constant belongs in the
        #     gate, not in a reading that was never taken.
        #
        # REMOVED in v1.13.14 (ml/exchange/R11D_REMOVAL_REGISTRATION_2026-09-08.md).
        # The band above kept a +15 for a wander of two cells or more, on the
        # argument that "two cells is movement the grid cannot manufacture". The
        # grid cannot; the music can. Wow and flutter are a few tenths of a
        # percent of frequency modulation at 0.5-10 Hz — tens of hertz at a
        # 17 kHz edge, at a rate three windows a minute apart cannot resolve,
        # on a 250 Hz grid. What this test actually read was "did the
        # edge-finder land in different cells in three windows of different
        # music", and the twelve-window probe of 2026-09-07 found that
        # statistic distributed identically on genuine CD rips and on MP3-192
        # transcodes. Issue #8's reporter saw the consequence on a full-length
        # pop track: at 30 s the three readings differed by two cells, 11D
        # called it tape flutter, 11B's roll-off plus this +15 cleared the
        # cassette gate, the file collected -40 with Rule 1 disabled and read
        # AUTHENTIC 0; at 120 s the windows overlapped, the wander read 0, and
        # the same file read FAKE 63 on two evidence families. The sample
        # length had not touched the reading; it had touched this statistic.
        #
        # Every measurement corpus this project owns is in 60 s excerpts, one
        # window each, NaN wander — so no corpus ever exercised this branch.
        # It is deleted, not retuned: there is no wander band on this grid that
        # means "tape". The wander is still logged; Rule 1's gate A reads the
        # same statistic for a different purpose and is untouched.
        if math.isnan(cutoff_std):
            logger.debug("RULE 11D: cutoff wander not computable (single window) - no contribution")
        else:
            logger.debug(
                f"RULE 11D: wander {cutoff_std:.0f} Hz logged, no contribution "
                "(removed in v1.13.14: a 250 Hz grid cannot read wow/flutter)"
            )

    except Exception as e:
        logger.error(f"RULE 11: Analysis error: {e}")
        return 0, reasons

    return max(0, cassette_score), reasons
