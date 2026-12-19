"""Data models for the new scoring system."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar, NamedTuple

if TYPE_CHECKING:
    import numpy as np

    from ..audio_cache import AudioCache


class BitrateMetrics(NamedTuple):
    """Container for bitrate-related metrics."""

    real_bitrate: float
    apparent_bitrate: int
    # None means "not measured": the segment-variance instrument is switched off
    # until it is validated (see calculator.py), and Rules 5 and 6 already read
    # None as "skip" rather than as a zero variance.
    variance: float | None
    # True when ``real_bitrate`` came from re-encoding the audio, and is therefore a
    # property of the SAMPLES. False when it is the size of the file on disk, which
    # is a property of the CONTAINER — the same audio then reads ~850 kbps as a FLAC
    # and 1411 kbps as a WAV, and anything that branches on it inherits issue #7.
    # Defaults False so a caller that does not say has not claimed a measurement.
    ratio_measured: bool = False


class AudioMetadata(NamedTuple):
    """Container for parsed audio metadata."""

    sample_rate: int
    bit_depth: int
    channels: int
    duration: float


@dataclass
class ScoringContext:
    """Context holding all data for the scoring process."""

    filepath: Path
    audio_meta: AudioMetadata
    bitrate_metrics: BitrateMetrics
    cutoff_freq: float
    # NaN, not 0.0: a caller that does not supply the wander has not measured
    # it, and 0.0 is a reading ("three windows in one 250 Hz cell"). See
    # spectrum.cutoff_wander.
    cutoff_std: float = float("nan")
    energy_ratio: float = 0.0
    # Residual spectral floor above the ~20.5 kHz wall (NaN = unknown / not in the
    # near-Nyquist 320 kbps zone). Drives Rule 1's wall-hardness gate.
    residual_floor_db: float = float("nan")
    # How far the spectrum falls across the detected edge (dB over 500 Hz), NaN
    # when no edge was found. Drives Rule 1's gate D: a slope is not a wall.
    edge_step_db: float = float("nan")
    # What is left above that edge (median dB of the band from cutoff + 1 kHz
    # to 0.993 x Nyquist, relative to the reference), NaN when unknown. Drives
    # Rule 1's depth gate: digital silence above the edge is a codec low-pass.
    floor_above_db: float = float("nan")

    # State updated during scoring
    mp3_bitrate_detected: int | None = None
    silence_ratio: float | None = None
    # Rule 11's cassette evidence (0-70). NOT part of the transcode score — the
    # calculator reads it to decide whether to protect the file. See Rule 11.
    cassette_score: int = 0
    # Rule 13's statistic, kept for reporting (NaN = the rule did not run).
    mdct_peak_ratio: float = float("nan")
    # Rule 14's statistic, and the families it declares as witnesses without
    # scoring. Kept separate from rule_scores on purpose: a family that adds no
    # points cannot be expressed in a points map, and conflating the two is what
    # MIN_FAMILY_CONTRIBUTION had to paper over. See evidence.POINTLESS_WITNESS_RULES.
    temporal_seam: float = float("nan")
    stereo_dead_run: float = float("nan")
    mp3_grid_ratio: float = float("nan")
    # Rule 13's two 2.1.0 readings, Rule 17's coherence and Rule 18's step (NaN =
    # not read). Kept for reporting, like the statistics above.
    vorbis_switch_ratio: float = float("nan")
    celt_ratio: float = float("nan")
    sbr_coherence: float = float("nan")
    # The 2.7.0 readings: Rule 13's AC-3 grid, Rule 17's trajectory.
    ac3_ratio: float = float("nan")
    sbr_trajectory: float = float("nan")
    side_step_db: float = float("nan")
    witness_families: set[str] = field(default_factory=set)
    current_score: int = 0
    reasons: list[str] = field(default_factory=list)

    # Per-rule score attribution (v1.8). Every add_score is credited to whichever
    # rule is executing, so a rule's own contribution can be read back per file —
    # which is what makes ml/rule_audit.py able to measure a single rule's AUC.
    # Without it, a dead rule (see Rule 9, AUC 0.51) is invisible inside the total.
    # The recorded delta is the RAW requested one, before ``max(0, …)`` clamping:
    # the clamp is a property of the running total, not of the rule's signal.
    rule_scores: dict[str, int] = field(default_factory=dict)
    # Score changes made by the calculator itself rather than by a rule object
    # (e.g. the cassette −40 bonus, the Rule 8 refinement rollback).
    UNCREDITED: "ClassVar[str]" = "_calculator"
    active_rule: str | None = None

    # Cache for heavy rules (Rules 11/13) - avoids reloading the file
    audio_data: "np.ndarray | None" = None  # numpy only imported under TYPE_CHECKING
    loaded_sample_rate: int | None = None
    cache: "AudioCache | None" = None  # AudioCache instance

    def add_score(self, score: int, new_reasons: list[str]):
        """Update score and reasons, crediting the delta to the running rule.

        The running total is deliberately allowed to go negative. Clamping at
        zero on *every* addition — as this did until v1.8 — silently destroys
        protection. Rule 8 is calculated first by design and contributes −50 to a
        genuine full-band file; that −50 was immediately clamped away, so when a
        later rule added +45 the file scored 45 instead of 0. Every protection
        rule that happened to run before a penalty was doing nothing at all,
        which is the exact opposite of "protect authentic files first".

        The clamp now happens once, on the final score, in ``new_calculate_score``.
        """
        key = self.active_rule or self.UNCREDITED
        self.rule_scores[key] = self.rule_scores.get(key, 0) + score
        self.current_score += score
        self.reasons.extend(new_reasons)
