"""Rule 17: spectral band replication — the high band is a copy of a lower one.

What it reads is in ``..sbr``. What it means: the energy above the SBR crossover was
rebuilt by a decoder from the band below, so the file went through HE-AAC (v1 or
v2), mp3PRO or a relative, however full its spectrum looks. Every cutoff rule
reads that file as untouched, and issue #12's HE-AAC v2 128 kbps transcode read
AUTHENTIC 0.

It is its own evidence family, ``sbr``: it reads neither the cutoff, nor a frame
grid, nor the stereo image, nor temporal variance, but a phase relation between
subbands that only a copy produces. Like Rule 13 it scores in two tiers and can
therefore reach SUSPICIOUS on its own and FAKE_CERTAIN only with a second family.

Since 2.7.0 a second reading of the same copy, the trajectory (``..sbr``): the
time course of a copied subband's energy follows its source's, at one shift. It
reaches HE-AAC v1 at 64 kbps, where the phase coherence reads inside the genuine
tail on most files. Same family, own bars; the rule still scores once, the
strongest tier either reading reaches.

Calibrated on the genuine population alone; see
ml/exchange/ISSUE12_CODEC_GRIDS_REGISTRATION_2026-10-04.md and
ml/exchange/COMPETITOR_IDEAS_REGISTRATION_2026-12-18.md.
"""

from __future__ import annotations

import logging

import numpy as np

from ...mono import shared_mono
from ..sbr import replication_coherence, replication_trajectory
from ..stationarity import is_stationary

logger = logging.getLogger(__name__)

# 1,151 labelled genuine files: median 0.086, p99.9 0.232, max 0.363. The review
# bar sits above the maximum, the hard bar 2.4 times the p99.9.
COHERENCE_REVIEW = 0.40
COHERENCE_HARD = 0.55

# The trajectory's sharpest peak over the next one (2.7.0), calibrated the same
# way on 1,173 labelled genuine files that could be read (98 more have too few
# live cells): median 0.003, p99 0.021, p99.9 0.036, max 0.093. The maximum is
# DJ Katapila, *Trotro instrumental*, whose curve oscillates; both bars sit above
# it (review 29 % clear, hard 83 %), not above the p99.9, so no labelled genuine
# file reaches either (ml/exchange/COMPETITOR_IDEAS_REGISTRATION_2026-12-18.md).
TRAJECTORY_REVIEW = 0.12
TRAJECTORY_HARD = 0.17

SCORE_HARD = 55
SCORE_REVIEW = 25


def apply_rule_17_sbr_replication(
    file_path: str,
    cutoff_freq: float,
    audio_data: np.ndarray | None = None,
    sample_rate: int | None = None,
) -> tuple[int, list[str], dict]:
    """Apply Rule 17. Returns ``(score_delta, reasons, details)``; 0 when it cannot read."""
    details: dict = {
        "sbr_coherence": float("nan"),
        "sbr_shift": -1,
        "sbr_trajectory": float("nan"),
        "sbr_trajectory_shift": -1,
    }
    if audio_data is None or sample_rate is None:
        return 0, [], details
    try:
        mono = audio_data if audio_data.ndim == 1 else shared_mono(audio_data)
        if is_stationary(mono, int(sample_rate)):
            logger.info("RULE 17: the spectrum does not move (a tone, not music): abstaining")
            return 0, [], details
        coherence, shift = replication_coherence(mono, int(sample_rate))
    except Exception as exc:
        logger.warning("RULE 17: replication reading failed: %s", exc)
        return 0, [], details

    details["sbr_coherence"] = float(coherence)
    details["sbr_shift"] = int(shift)
    if np.isfinite(coherence):
        logger.info("RULE 17: replication coherence %.3f at a %d-subband shift", coherence, shift)
    points, reason = _tier(
        coherence, COHERENCE_REVIEW, COHERENCE_HARD, f"phase coherence {coherence:.2f}", shift
    )
    if points >= SCORE_HARD:
        return points, [reason], details

    # The 2.7.0 reading, only while it can still raise the tier.
    try:
        trajectory, t_shift = replication_trajectory(mono, int(sample_rate))
    except Exception as exc:
        logger.warning("RULE 17: trajectory reading failed: %s", exc)
        trajectory, t_shift = float("nan"), -1
    details["sbr_trajectory"] = float(trajectory)
    details["sbr_trajectory_shift"] = int(t_shift)
    if np.isfinite(trajectory):
        logger.info("RULE 17: trajectory peak %.3f at a %d-subband shift", trajectory, t_shift)
    more, more_reason = _tier(
        trajectory,
        TRAJECTORY_REVIEW,
        TRAJECTORY_HARD,
        f"energy trajectories correlated, peak {trajectory:.2f},",
        t_shift,
    )
    if more > points:
        points, reason = more, more_reason
    return (points, [reason], details) if points else (0, [], details)


def _tier(value: float, review: float, hard: float, what: str, shift: int) -> tuple[int, str]:
    """Points and reason for one reading against its own bars."""
    if not np.isfinite(value) or value < review:
        return 0, ""
    if value >= hard:
        return SCORE_HARD, (
            f"R17: the high band is a copy of a lower one (SBR, as in HE-AAC) — {what} "
            f"across a {shift}-subband shift (+{SCORE_HARD}pts)"
        )
    return SCORE_REVIEW, (
        f"R17: possible band replication ({what} across a {shift}-subband shift) "
        f"(+{SCORE_REVIEW}pts)"
    )
