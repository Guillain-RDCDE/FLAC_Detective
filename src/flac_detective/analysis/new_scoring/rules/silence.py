"""Silence analysis rules (Rule 7)."""

import logging
from typing import TYPE_CHECKING

import numpy as np
import soundfile as sf

from ..silence import analyze_silence_ratio, detect_clicks_and_pops, detect_vinyl_noise

if TYPE_CHECKING:
    from ...audio_cache import AudioCache

logger = logging.getLogger(__name__)


def _decoded_audio(file_path: str, cache: "AudioCache | None") -> tuple[np.ndarray, int]:
    """The file's samples, from the analysis cache when it holds them whole.

    Rule 7 used to decode the file again for each of its two phases, on top of
    the decode every other rule shares: up to three full decodes per file, and
    two extra copies of a long track in memory at once. The cache holds the
    same samples — the same local file, read by the same ``sf.read`` at the
    same float64 dtype — so reading it changes nothing but the cost. Only a
    complete read is used; a partial one keeps the direct read, whose failure
    on a damaged file is the behaviour this rule has always had.

    ``sf.read`` returns a mono file as a 1-D array and the cache keeps it 2-D,
    so a single channel is taken out of its column, as the direct read gives it.
    """
    loaded = cache.complete_audio_if_loaded() if cache is not None else None
    if loaded is None:
        data, rate = sf.read(file_path)
        return np.asarray(data), int(rate)
    data, rate = loaded
    if data.ndim > 1 and data.shape[1] == 1:
        data = data[:, 0]
    return np.asarray(data), int(rate)


def apply_rule_7_silence_analysis(
    file_path: str,
    cutoff_freq: float,
    sample_rate: int,
    cache: "AudioCache | None" = None,
) -> tuple[int, list[str], float | None]:
    """Apply Rule 7: Silence Analysis and Vinyl Noise Detection (IMPROVED - 3 PHASES).

    Analyzes audio to distinguish between:
    - Converted MP3s (artificial dither in silence)
    - Authentic FLACs (natural silence)
    - Authentic vinyl rips (surface noise)

    Only applied if cutoff frequency is in the ambiguous zone (19-21.5 kHz).

    PHASE 1 - Dither Test (existing):
        +50 points if ratio > 0.3 (TRANSCODE - Dither detected)
        -50 points if ratio < 0.15 (AUTHENTIC - Natural silence)
        0 points if 0.15 <= ratio <= 0.3 (UNCERTAIN -> Phase 2)

    PHASE 2 - Vinyl Noise Detection (NEW):
        Activated if Phase 1 gives 0 points (uncertain zone)
        Analyzes noise characteristics above cutoff frequency
        -40 points if vinyl noise detected (AUTHENTIC vinyl)
        +20 points if no noise (DIGITAL upsample suspect)
        0 points if noise with pattern (UNCERTAIN -> Phase 3)

    PHASE 3 - Clicks & Pops (OPTIONAL):
        Activated if vinyl noise detected in Phase 2
        Counts brief transients typical of vinyl
        -10 points if 5-50 clicks/min (CONFIRMS vinyl)
        0 points otherwise

    Total Score Range: -50 to +50 points. (An earlier docstring said "-100 to
    +70": impossible — both Phase 1 verdicts return early, so -50/-40/-10 and
    +50/+20 never combine. Caught by the 2026-08 claims audit.)

    Args:
        file_path: Path to the FLAC file
        cutoff_freq: Detected cutoff frequency in Hz
        sample_rate: Sample rate in Hz
        cache: The analysis cache. When it already holds the complete decode,
            both phases read it instead of decoding the file again.

    Returns:
        Tuple of (score_delta, list_of_reasons, silence_ratio)
    """
    score = 0
    reasons: list[str] = []
    ratio = None

    # 1. Check activation condition
    # Zone ambiguë : 19 kHz à 21.5 kHz
    MIN_AMBIGUOUS_FREQ = 19000
    MAX_AMBIGUOUS_FREQ = 21500

    if not (MIN_AMBIGUOUS_FREQ <= cutoff_freq <= MAX_AMBIGUOUS_FREQ):
        logger.debug(
            f"RULE 7: Skipped (cutoff {cutoff_freq:.0f} Hz outside ambiguous range "
            f"{MIN_AMBIGUOUS_FREQ}-{MAX_AMBIGUOUS_FREQ} Hz)"
        )
        return score, reasons, ratio

    logger.info("RULE 7: Activation - Analyzing silences and vinyl characteristics...")

    # ========== PHASE 1: DITHER TEST ==========
    # analyze_silence_ratio is imported at module level

    complete = cache if cache is not None and cache.complete_audio_if_loaded() else None
    ratio, status, _, _ = analyze_silence_ratio(file_path, cache=complete)

    if ratio is None:
        logger.info(f"RULE 7 Phase 1: Analysis failed or skipped ({status})")
        return score, reasons, ratio

    # Interpret ratio
    if ratio > 0.3:
        score += 50
        reasons.append(
            f"R7-P1: Artificial dither detected in silences (ratio {ratio:.2f} > 0.3) (+50pts)"
        )
        logger.info(f"RULE 7 Phase 1: +50 points (TRANSCODE - Ratio {ratio:.2f} > 0.3)")
        return score, reasons, ratio  # Stop here, clear transcode

    elif ratio < 0.15:
        score -= 50
        reasons.append(f"R7-P1: Clean natural silence (ratio {ratio:.2f} < 0.15) (-50pts)")
        logger.info(f"RULE 7 Phase 1: -50 points (AUTHENTIC - Ratio {ratio:.2f} < 0.15)")
        return score, reasons, ratio  # Stop here, clear authentic

    else:
        # UNCERTAIN ZONE (0.15 <= ratio <= 0.3) -> Continue to Phase 2
        logger.info(
            f"RULE 7 Phase 1: Ratio {ratio:.2f} in uncertain zone (0.15-0.3) -> Proceeding to Phase 2"
        )

    # ========== PHASE 2: VINYL NOISE DETECTION ==========
    # detect_vinyl_noise is imported at module level

    try:
        audio_data, sr = _decoded_audio(file_path, cache)
        is_vinyl, vinyl_details = detect_vinyl_noise(audio_data, sr, cutoff_freq)

        if is_vinyl:
            # Vinyl noise detected -> Authentic vinyl rip
            score -= 40
            reasons.append(
                f"R7-P2: Vinyl noise detected (energy={vinyl_details['energy_db']:.1f}dB, "
                f"autocorr={vinyl_details['autocorr']:.2f}) (-40pts)"
            )
            logger.info(
                f"RULE 7 Phase 2: -40 points (VINYL DETECTED - "
                f"energy={vinyl_details['energy_db']:.1f}dB)"
            )

            # ========== PHASE 3: CLICKS & POPS (OPTIONAL) ==========
            # detect_clicks_and_pops is imported at module level

            _num_clicks, clicks_per_min = detect_clicks_and_pops(audio_data, sr)

            if 5 <= clicks_per_min <= 50:
                # Typical vinyl click rate -> Confirms vinyl
                score -= 10
                reasons.append(
                    f"R7-P3: Vinyl clicks detected ({clicks_per_min:.1f} clicks/min) (-10pts)"
                )
                logger.info(
                    f"RULE 7 Phase 3: -10 points (VINYL CONFIRMED - "
                    f"{clicks_per_min:.1f} clicks/min)"
                )
            else:
                logger.debug(
                    f"RULE 7 Phase 3: No vinyl clicks confirmation "
                    f"({clicks_per_min:.1f} clicks/min outside 5-50 range)"
                )

        elif vinyl_details["energy_db"] < -70:
            # No noise above cutoff -> Digital upsample suspect
            score += 20
            reasons.append(
                f"R7-P2: No noise above cutoff (energy={vinyl_details['energy_db']:.1f}dB) "
                f"-> Digital upsampling suspect (+20pts)"
            )
            logger.info(
                f"RULE 7 Phase 2: +20 points (NO NOISE - "
                f"digital upsample suspect, energy={vinyl_details['energy_db']:.1f}dB)"
            )

        else:
            # Noise present but with pattern (not vinyl-like)
            reasons.append(
                f"R7-P2: Noise with pattern detected (autocorr={vinyl_details['autocorr']:.2f}) "
                f"-> Uncertain (0pts)"
            )
            logger.info(
                f"RULE 7 Phase 2: 0 points (UNCERTAIN - "
                f"noise with pattern, autocorr={vinyl_details['autocorr']:.2f})"
            )

    except Exception as e:
        logger.error(f"RULE 7 Phase 2/3: Error during vinyl analysis: {e}")
        # If Phase 2 fails, just return Phase 1 result (0 points)
        reasons.append("R7-P2: Vinyl analysis failed (0pts)")

    logger.info(f"RULE 7: Total score = {score:+d} points")

    return score, reasons, ratio
