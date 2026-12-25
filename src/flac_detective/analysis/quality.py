"""Audio quality analysis (clipping, DC offset, corruption).

This module provides a comprehensive audio quality analysis framework using
a strategy pattern for different quality detectors.
"""

import logging
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

from .mono import mono_mix
from .new_scoring.audio_loader import is_temporary_decoder_error, sf_blocks
from .progress import SCAN_REPORTS_PER_FILE

logger = logging.getLogger(__name__)


def _ignore_substage(_detail: str) -> None:
    """The default progress reporter: nobody is listening, so do nothing."""


# Frames per block of the quality scan: ``sf_blocks``'s own default, so the
# blocks cut from a decode in memory are the ones the file is read in.
_SCAN_BLOCK = 16384


def _decoded_blocks(decoded: np.ndarray) -> Iterator[np.ndarray]:
    """The blocks ``sf_blocks(path, dtype="float32")`` yields, cut from the decode.

    Same frames per block, same order, same dtype, C-contiguous, and one
    dimension for a mono file, as libsndfile returns it.
    """
    frames = decoded[:, 0] if decoded.shape[1] == 1 else decoded
    for start in range(0, len(frames), _SCAN_BLOCK):
        yield frames[start : start + _SCAN_BLOCK].astype(np.float32)


def _silence_bounds(
    decoded: np.ndarray, silence: "SilenceDetector", threshold: float
) -> tuple[Any, Any]:
    """First and last non-silent frame of a decode in memory, or ``(None, None)``.

    What ``SilenceDetector.scan_chunk`` accumulates over every block, read
    from the two ends: forward to the first block holding a frame over the
    threshold, then backward to the last one.
    """
    frames = decoded[:, 0] if decoded.shape[1] == 1 else decoded
    first = None
    for start in range(0, len(frames), _SCAN_BLOCK):
        chunk = frames[start : start + _SCAN_BLOCK].astype(np.float32)
        first, _ = silence.scan_chunk(chunk, start, threshold, None, None)
        if first is not None:
            break
    if first is None:
        return None, None
    last = None
    for start in range((len(frames) - 1) // _SCAN_BLOCK * _SCAN_BLOCK, -1, -_SCAN_BLOCK):
        chunk = frames[start : start + _SCAN_BLOCK].astype(np.float32)
        _, last = silence.scan_chunk(chunk, start, threshold, None, None)
        if last is not None:
            break
    return first, last


def scan_quality_in_one_pass(
    filepath: Path,
    clipping: "ClippingDetector",
    dc_offset: "DCOffsetDetector",
    silence: "SilenceDetector",
    on_scan: Callable[[int, int], None] | None = None,
    decoded: np.ndarray | None = None,
) -> dict[str, dict[str, Any]] | None:
    """Clipping, DC offset and silence from ONE traversal of the file.

    These three detectors each streamed the whole file on their own. Measured on
    a 20-minute track, that was 87% of the analysis and the three shares were
    equal (13.1 s, 11.7 s, 12.9 s) — because the three passes ARE the same pass.
    The cost is the reading, not the arithmetic. See
    ``ml/exchange/QUALITY_SINGLE_PASS_REGISTRATION_2026-09-18.md``.

    **Exact by construction, not by tolerance.** The same blocks are read in the
    same order at the same dtype, the same integer count is incremented, and the
    same Python float accumulates the same per-block ``np.sum`` in the same
    sequence. Nothing is reassociated or re-derived, and each result dict is
    built by the detector that owns it, from the methods ``detect`` itself uses.

    The audio already sitting in ``AudioCache`` was long NOT used here: the
    obvious in-memory pass averages per-channel means where this path takes one
    sum over one total, which is the same number in algebra and not in floating
    point. ``decoded`` is that audio, used the other way round: cut into the
    blocks the file would have been read in, each converted to the dtype it
    would have been read at, and put through the same expressions in the same
    order (``_decoded_blocks``). The decode is the same decode; reading the
    file a second time only produced the same blocks again. The silence bounds
    are the first and the last frame over the threshold, a test each frame
    passes or fails on its own, so they are looked for from both ends instead
    of in every block.

    Args:
        filepath: The file to read.
        clipping: Detector owning the clipping arithmetic.
        dc_offset: Detector owning the DC arithmetic.
        silence: Detector owning the silence bounds.
        decoded: The complete decode of ``filepath`` as ``(frames, channels)``,
            if the caller already holds it. Ignored unless its shape is the
            one the file's header announces.
        on_scan: Called with ``(frames_done, frames_total)`` as the traversal
            advances. This scan is the longest single step of an analysis, and
            it is indivisible, so a position inside it is the only honest thing
            left to report while it runs.

    Returns:
        The three result dicts, or None if anything at all went wrong — in which
        case the caller runs the three detectors separately, exactly as before.
        Their individual ``try/except`` is a feature on a damaged file: one
        detector failing must not silence the other two.
    """
    try:
        info = sf.info(str(filepath))
        total_frames = info.frames

        if total_frames == 0:
            return {
                "clipping": clipping.empty_result(),
                "dc_offset": dc_offset.empty_result(),
                "silence": silence.empty_result(),
            }

        clip_threshold = clipping.threshold
        silence_threshold = 10 ** (silence.threshold_db / 20)

        clipped_samples = 0
        sum_of_samples = 0.0
        first_non_silent_frame = None
        last_non_silent_frame = None
        current_frame = 0

        # Report a position every 5% of the file rather than every block: blocks
        # are 16 384 frames, so a 20-minute track is some 3 200 of them and one
        # event each would be noise. `max(1, ...)` because a file shorter than
        # twenty blocks must still report, and a step of 0 would report forever.
        report_every = max(1, total_frames // SCAN_REPORTS_PER_FILE) if on_scan else 0
        next_report = report_every

        in_memory = (
            decoded is not None
            and decoded.ndim == 2
            and decoded.shape == (total_frames, info.channels)
        )
        if in_memory and decoded is not None:
            blocks = _decoded_blocks(decoded)
            first_non_silent_frame, last_non_silent_frame = _silence_bounds(
                decoded, silence, silence_threshold
            )
        else:
            blocks = sf_blocks(str(filepath), dtype="float32")
        for chunk in blocks:
            # A count of the samples at or over the threshold; the sum of the
            # booleans, without the pass that adds them up as integers.
            clipped_samples += int(np.count_nonzero(np.abs(chunk) >= clip_threshold))
            sum_of_samples += float(np.sum(chunk))
            if not in_memory:
                first_non_silent_frame, last_non_silent_frame = silence.scan_chunk(
                    chunk,
                    current_frame,
                    silence_threshold,
                    first_non_silent_frame,
                    last_non_silent_frame,
                )
            current_frame += len(chunk)

            if on_scan is not None and current_frame >= next_report:
                on_scan(current_frame, total_frames)
                # From where we actually are, not from the missed boundary: a
                # block can cross several steps on a short file, and stepping
                # from the boundary would then fire once per step in a row.
                next_report = current_frame + report_every

        if on_scan is not None:
            # The last block rarely lands on a step, and a caller left at 95%
            # cannot tell a finished scan from a stalled one.
            on_scan(current_frame, total_frames)

        return {
            # Both counts run over every sample of every channel, so both
            # denominators are frames * channels. Until v2.0 the clipping one
            # was `frames`: a stereo file read up to 200 % clipped, and a file
            # with one clipped sample per 10 000 frames read "clipped" on a
            # 0.01 % bar it did not actually reach.
            "clipping": clipping.result_from_counts(clipped_samples, total_frames * info.channels),
            "dc_offset": dc_offset.result_from_sum(sum_of_samples, total_frames * info.channels),
            "silence": silence.result_from_bounds(
                first_non_silent_frame, last_non_silent_frame, total_frames, info.samplerate
            ),
        }
    except Exception as e:
        logger.warning(
            "Single-pass quality scan failed for %s (%s); falling back to three separate passes",
            filepath.name,
            e,
        )
        return None


# ============================================================================
# SEVERITY CALCULATION HELPERS
# ============================================================================


def _calculate_clipping_severity(percentage: float) -> str:
    """Calculate clipping severity based on percentage.

    Args:
        percentage: Percentage of clipped samples.

    Returns:
        Severity level: 'none', 'light', 'moderate', 'severe'.
    """
    if percentage == 0:
        return "none"
    elif percentage < 0.01:
        return "light"  # < 0.01% = a few peaks
    elif percentage < 0.1:
        return "moderate"  # 0.01-0.1% = noticeable issue
    else:
        return "severe"  # > 0.1% = very problematic


def _calculate_dc_offset_severity(abs_offset: float, threshold: float) -> str:
    """Calculate DC offset severity based on absolute offset.

    Args:
        abs_offset: Absolute DC offset value.
        threshold: Detection threshold.

    Returns:
        Severity level: 'none', 'light', 'moderate', 'severe'.
    """
    if abs_offset < threshold:
        return "none"
    elif abs_offset < 0.01:
        return "light"  # < 1%
    elif abs_offset < 0.05:
        return "moderate"  # 1-5%
    else:
        return "severe"  # > 5%


def _calculate_silence_issue_type(leading: float, trailing: float, threshold: float = 2.0) -> str:
    """Calculate silence issue type.

    Args:
        leading: Leading silence duration in seconds.
        trailing: Trailing silence duration in seconds.
        threshold: Threshold for issue detection (default 2.0 seconds).

    Returns:
        Issue type: 'none', 'leading', 'trailing', 'both', 'full_silence'.
    """
    if leading > threshold and trailing > threshold:
        return "both"
    elif leading > threshold:
        return "leading"
    elif trailing > threshold:
        return "trailing"
    else:
        return "none"


# ============================================================================
# ABSTRACT BASE CLASS FOR QUALITY DETECTORS
# ============================================================================


class QualityDetector(ABC):
    """Abstract base class for quality detectors."""

    @abstractmethod
    def detect(self, **kwargs: Any) -> dict[str, Any]:
        """Run the quality detection.

        Returns:
            Dictionary with detection results.
        """
        pass

    @property
    def name(self) -> str:
        """Get detector name."""
        return self.__class__.__name__


# ============================================================================
# CONCRETE DETECTOR IMPLEMENTATIONS
# ============================================================================


class ClippingDetector(QualityDetector):
    """Detects audio clipping."""

    def __init__(self, threshold: float = 0.99):
        """Initialize clipping detector.

        Args:
            threshold: Detection threshold (0.99 = 99% of max range).
        """
        self.threshold = threshold

    def empty_result(self) -> dict[str, Any]:
        """The answer for a file with no frames."""
        return {
            "has_clipping": False,
            "clipping_percentage": 0.0,
            "clipped_samples": 0,
            "severity": "none",
        }

    def result_from_counts(self, clipped_samples: int, total_samples: int) -> dict[str, Any]:
        """Turn the streamed totals into the result dict.

        The single source of this arithmetic: the one-pass scan
        (:func:`scan_quality_in_one_pass`) accumulates the same two integers and
        builds its answer here, so the two paths cannot drift apart.
        """
        clipping_percentage = (clipped_samples / total_samples) * 100 if total_samples > 0 else 0
        return {
            "has_clipping": clipping_percentage > 0.01,
            "clipping_percentage": round(clipping_percentage, 4),
            "clipped_samples": clipped_samples,
            "severity": _calculate_clipping_severity(clipping_percentage),
        }

    def detect(self, **kwargs: Any) -> dict[str, Any]:
        """Detect clipping in audio data.

        Args:
            data: Audio data (mono or stereo).

        Returns:
            Dictionary with detection results.
        """
        filepath: Path = kwargs["filepath"]
        total_samples = 0
        clipped_samples = 0

        try:
            # Get total frames from file info to avoid iterating just for the count
            info = sf.info(str(filepath))
            total_samples = info.frames * info.channels  # the count below spans channels

            if total_samples == 0:
                return self.empty_result()

            # Use sf_blocks to iterate
            for chunk in sf_blocks(str(filepath), dtype="float32"):
                clipped_samples += int(np.sum(np.abs(chunk) >= self.threshold))

            return self.result_from_counts(clipped_samples, total_samples)
        except Exception as e:
            logger.warning(f"Clipping detection failed for {filepath.name}: {e}")
            return {
                "has_clipping": False,
                "clipping_percentage": 0.0,
                "clipped_samples": 0,
                "severity": "error",
            }


class DCOffsetDetector(QualityDetector):
    """Detects DC offset (waveform offset)."""

    def __init__(self, threshold: float = 0.001):
        """Initialize DC offset detector.

        Args:
            threshold: Detection threshold (absolute value).
        """
        self.threshold = threshold

    def empty_result(self) -> dict[str, Any]:
        """The answer for a file with no frames."""
        return {
            "has_dc_offset": False,
            "dc_offset_value": 0.0,
            "severity": "none",
        }

    def result_from_sum(self, sum_of_samples: float, total_samples: int) -> dict[str, Any]:
        """Turn the streamed sum into the result dict.

        Shared with :func:`scan_quality_in_one_pass`, which accumulates the very
        same Python float in the very same block order. Note this is NOT a mean
        of per-channel means (as the audio in ``AudioCache`` would invite), which
        is equal in algebra and not in floating point.
        """
        dc_offset = sum_of_samples / total_samples if total_samples > 0 else 0.0
        abs_offset = abs(dc_offset)
        return {
            "has_dc_offset": abs_offset >= self.threshold,
            "dc_offset_value": round(dc_offset, 6),
            "severity": _calculate_dc_offset_severity(abs_offset, self.threshold),
        }

    def detect(self, **kwargs: Any) -> dict[str, Any]:
        """Detect DC offset in audio data.

        Args:
            data: Audio data (mono or stereo).

        Returns:
            Dictionary with detection results.
        """
        filepath: Path = kwargs["filepath"]
        total_samples = 0
        sum_of_samples = 0.0

        try:
            info = sf.info(str(filepath))
            total_samples = info.frames * info.channels  # sum across all samples in all channels

            if total_samples == 0:
                return self.empty_result()

            # Use sf_blocks to iterate
            for chunk in sf_blocks(str(filepath), dtype="float32"):
                sum_of_samples += float(np.sum(chunk))

            return self.result_from_sum(sum_of_samples, total_samples)
        except Exception as e:
            logger.warning(f"DC offset detection failed for {filepath.name}: {e}")
            return {
                "has_dc_offset": False,
                "dc_offset_value": 0.0,
                "severity": "error",
            }


class CorruptionDetector(QualityDetector):
    """Checks if audio file is readable and valid by iterating through it."""

    def detect(self, **kwargs: Any) -> dict[str, Any]:
        """Detect whether the file is readable and fully decodable."""
        filepath: Path = kwargs["filepath"]
        frames_read = 0
        try:
            # Use sf.info for a quick header check
            info = sf.info(str(filepath))

            # Iterate through all blocks to ensure the whole file is decodable,
            # checking EVERY block for NaN/Inf (until v2.0 only the last block
            # was looked at, and a file with no blocks at all raised on an
            # unbound name that was then reported as a corruption).
            for chunk in sf_blocks(str(filepath)):
                frames_read += len(chunk)
                if not np.all(np.isfinite(chunk)):
                    return {
                        "is_corrupted": True,
                        "readable": True,
                        "error": "File contains NaN or Inf values",
                        "frames_read": frames_read,
                    }

            if frames_read != info.frames:
                return {
                    "is_corrupted": True,
                    "readable": True,
                    "error": f"Incomplete read: expected {info.frames}, got {frames_read}",
                    "frames_read": frames_read,
                    "partial_analysis": True,
                }

            return {
                "is_corrupted": False,
                "readable": True,
                "error": None,
                "frames_read": frames_read,
            }

        except Exception as e:
            error_msg = str(e)
            is_temp = is_temporary_decoder_error(error_msg)

            # If we read SOME frames before error, it's a partial read (not fully corrupt)
            if frames_read > 0:
                logger.warning(
                    f"Partial read for {filepath.name}: {frames_read} frames read before error: {error_msg}"
                )
                return {
                    "is_corrupted": False,  # NOT corrupted - just incomplete
                    "readable": True,  # We CAN read it partially
                    "error": error_msg,
                    "frames_read": frames_read,
                    "partial_analysis": True,  # Analysis will be partial
                }
            else:
                # Zero frames read - truly corrupted
                logger.error(
                    f"Corruption check failed for {filepath.name}: {error_msg} (0 frames readable)"
                )
                return {
                    "is_corrupted": not is_temp,  # Only mark as corrupted if it's NOT a temporary error
                    "readable": False,
                    "error": error_msg,
                    "frames_read": 0,
                    "partial_analysis": True,
                }


class SilenceDetector(QualityDetector):
    """Detects abnormal silence (leading/trailing)."""

    def __init__(self, threshold_db: float = -60.0, silence_threshold_sec: float = 2.0):
        """Initialize silence detector.

        Args:
            threshold_db: Silence threshold in dB (default -60dB).
            silence_threshold_sec: Threshold for issue detection (default 2.0 seconds).
        """
        self.threshold_db = threshold_db
        self.silence_threshold_sec = silence_threshold_sec

    def empty_result(self) -> dict[str, Any]:
        """The answer for a file with no frames."""
        return {
            "has_silence_issue": False,
            "leading_silence_sec": 0.0,
            "trailing_silence_sec": 0.0,
            "issue_type": "none",
        }

    def scan_chunk(
        self,
        chunk: np.ndarray,
        current_frame: int,
        threshold: float,
        first_non_silent_frame: Any,
        last_non_silent_frame: Any,
    ) -> Any:
        """Update the first/last non-silent frame from one block.

        Shared with :func:`scan_quality_in_one_pass` so both paths look at the
        block exactly the same way.
        """
        # Convert to mono for silence detection
        mono_chunk = mono_mix(np.abs(chunk)) if chunk.ndim > 1 else np.abs(chunk)

        non_silent_indices = np.where(mono_chunk > threshold)[0]

        if non_silent_indices.size > 0:
            if first_non_silent_frame is None:
                first_non_silent_frame = current_frame + non_silent_indices[0]
            last_non_silent_frame = current_frame + non_silent_indices[-1]

        return first_non_silent_frame, last_non_silent_frame

    def result_from_bounds(
        self,
        first_non_silent_frame: Any,
        last_non_silent_frame: Any,
        total_frames: int,
        samplerate: int,
    ) -> dict[str, Any]:
        """Turn the scanned bounds into the result dict."""
        if first_non_silent_frame is None:  # Entire file is silent
            return {
                "has_silence_issue": True,
                "leading_silence_sec": total_frames / samplerate,
                "trailing_silence_sec": 0.0,
                "issue_type": "full_silence",
            }

        leading_silence = first_non_silent_frame / samplerate
        trailing_silence = (total_frames - 1 - last_non_silent_frame) / samplerate

        has_issue = bool(
            leading_silence > self.silence_threshold_sec
            or trailing_silence > self.silence_threshold_sec
        )
        return {
            "has_silence_issue": has_issue,
            "leading_silence_sec": round(float(leading_silence), 2),
            "trailing_silence_sec": round(float(trailing_silence), 2),
            "issue_type": _calculate_silence_issue_type(
                leading_silence, trailing_silence, self.silence_threshold_sec
            ),
        }

    def detect(self, **kwargs: Any) -> dict[str, Any]:
        """Detect abnormal silence in audio data.

        Args:
            data: Audio data.
            samplerate: Sampling rate.

        Returns:
            Dictionary with detection results.
        """
        filepath: Path = kwargs["filepath"]
        try:
            info = sf.info(str(filepath))
            samplerate = info.samplerate
            total_frames = info.frames

            if total_frames == 0:
                return self.empty_result()

            threshold = 10 ** (self.threshold_db / 20)
            first_non_silent_frame = None
            last_non_silent_frame = None
            current_frame = 0

            for chunk in sf_blocks(str(filepath), dtype="float32"):
                first_non_silent_frame, last_non_silent_frame = self.scan_chunk(
                    chunk, current_frame, threshold, first_non_silent_frame, last_non_silent_frame
                )
                current_frame += len(chunk)

            return self.result_from_bounds(
                first_non_silent_frame, last_non_silent_frame, total_frames, samplerate
            )

        except Exception as e:
            logger.warning(f"Silence detection failed for {filepath.name}: {e}")
            return {
                "has_silence_issue": False,
                "leading_silence_sec": 0.0,
                "trailing_silence_sec": 0.0,
                "issue_type": "error",
            }


# The depth detector reads this many windows of this many frames, spread evenly
# over the file. Until 2.2.0 it read the first 10,000 frames of the left channel
# only — 0.1 s at 96 kHz — and a genuine 24-bit track that opens with digital
# silence or a fade-in read "16-bit exact" on that chunk and was labelled
# PADDED_DEPTH (hi-res axis registration, 2026-10-07).
_DEPTH_WINDOWS = 8
_DEPTH_WINDOW_FRAMES = 10_000


def _trailing_zero_bits(values: np.ndarray) -> int:
    """The smallest number of trailing zero bits over an array of non-zero int32."""
    v = values.astype(np.int64) & 0xFFFFFFFF
    tz = np.zeros(v.shape, dtype=np.int64)
    for b in (16, 8, 4, 2, 1):
        mask = (v & ((1 << b) - 1)) == 0
        tz[mask] += b
        v[mask] >>= b
    return int(tz.min())


# 2.7.0: two ways a 16-bit source reaches a 24-bit container WITHOUT leaving its
# low byte at zero, so the trailing-zero count above reads them as 24-bit. Bars
# calibrated on 24-bit files of the genuine population alone
# (ml/exchange/COMPETITOR_IDEAS_REGISTRATION_2026-12-18.md).
#
# * A gain applied in the 24-bit domain (normalisation, a volume change) maps
#   every 16-bit value k to round(g * 256 * k): the values used form a lattice
#   g * 256 apart. A genuine 24-bit recording uses neighbouring values.
#   Lattices whose step is a power of two are a native 17-20-bit converter's
#   (or plain padding, read above) and are left alone.
# * Dither of a few 24-bit LSB added to a 16-bit source keeps nearly every
#   sample within a few LSB of a multiple of 256.
_LATTICE_LOUD_DBFS = -60.0
_LATTICE_MIN_SAMPLES = 20_000
_LATTICE_WINDOWS = (1 << 12, 1 << 14, 1 << 16, 1 << 18)
_LATTICE_MIN_UNIQUE = 64
_LATTICE_MIN_GAP = 16
_LATTICE_REGULAR_SHARE = 0.7
_NEAR_GRID_LSB = 12
NEAR_GRID_SHARE_BAR = 0.97


def _is_power_of_two_step(step: float) -> bool:
    nearest = 2.0 ** round(np.log2(max(step, 1.0)))
    return bool(abs(step - nearest) <= 1.0)


def lattice_reading(q24: np.ndarray) -> dict[str, float]:
    """The 16-bit lattice a 24-bit signal may still sit on.

    Args:
        q24: Samples as 24-bit integers (any shape).

    Returns:
        ``near_grid_share``: of the samples louder than -60 dBFS, the share
        within 12 LSB of a multiple of 256 (about 0.1 for a genuine 24-bit
        signal); ``lattice_step``: the regular spacing of the values used, when
        they form a lattice whose step is not a power of two, else NaN. Both
        NaN when too few loud samples were read.
    """
    magnitude = np.abs(q24.astype(np.int64)).ravel()
    loud = magnitude[magnitude >= int((1 << 23) * 10 ** (_LATTICE_LOUD_DBFS / 20))]
    if loud.size < _LATTICE_MIN_SAMPLES:
        return {"near_grid_share": float("nan"), "lattice_step": float("nan")}
    residue = loud % 256
    near = float((np.minimum(residue, 256 - residue) <= _NEAR_GRID_LSB).mean())
    step = float("nan")
    for low in _LATTICE_WINDOWS:
        used = np.unique(magnitude[(magnitude >= low) & (magnitude < 4 * low)])
        if used.size < _LATTICE_MIN_UNIQUE:
            continue
        gaps = np.diff(used)
        median_gap = float(np.median(gaps))
        regular = float((np.abs(gaps - median_gap) <= 2).mean())
        if (
            float(np.percentile(gaps, 10)) > _LATTICE_MIN_GAP
            and regular >= _LATTICE_REGULAR_SHARE
            and not _is_power_of_two_step(median_gap)
        ):
            step = median_gap
            break
    return {"near_grid_share": near, "lattice_step": step}


def estimate_true_depth(filepath: Path) -> dict[str, Any]:
    """Read the bits a file actually uses, in windows spread over its length.

    libsndfile left-justifies every integer format into int32, so a sample that
    only ever used 16 bits has at least 16 trailing zero bits, one that used 24
    has at least 8, and one that uses all 32 may have none. Float samples are
    converted the same way (a 16-bit value stored as float comes back with its
    16 trailing zeros intact). Silent samples say nothing and are skipped; a
    file with no non-zero sample in any window is reported undecidable.

    Returns ``{estimated_depth, nonzero_samples, windows_read}`` with
    ``estimated_depth`` in (16, 24, 32) or 0 when undecidable.
    """
    min_tz = 32
    nonzero = 0
    windows = 0
    kept: list[np.ndarray] = []
    with sf.SoundFile(str(filepath)) as handle:
        frames = handle.frames
        if frames <= 0:
            return {"estimated_depth": 0, "nonzero_samples": 0, "windows_read": 0}
        if frames <= _DEPTH_WINDOW_FRAMES * _DEPTH_WINDOWS:
            starts = list(range(0, frames, _DEPTH_WINDOW_FRAMES))
        else:
            span = frames - _DEPTH_WINDOW_FRAMES
            starts = [span * i // (_DEPTH_WINDOWS - 1) for i in range(_DEPTH_WINDOWS)]
        # libsndfile does NOT scale float samples when they are read as integers
        # (a value of 0.5 reads as 0, and only the sign survives): a float file
        # is read as float64 and scaled by 2^31 here. A 16-bit value stored as
        # float is k / 32768 exactly, so k * 65536 comes back exact.
        is_float = handle.subtype in ("FLOAT", "DOUBLE")
        for start in starts:
            handle.seek(start)
            if is_float:
                raw = handle.read(_DEPTH_WINDOW_FRAMES, dtype="float64", always_2d=True)
                block = np.rint(np.clip(raw, -1.0, 1.0) * 2147483648.0).astype(np.int64)
                block = np.clip(block, -2147483648, 2147483647).astype(np.int32)
            else:
                block = handle.read(_DEPTH_WINDOW_FRAMES, dtype="int32", always_2d=True)
            windows += 1
            flat = block.reshape(-1)
            flat = flat[flat != 0]
            if flat.size == 0:
                continue
            nonzero += int(flat.size)
            min_tz = min(min_tz, _trailing_zero_bits(flat))
            kept.append(flat)
    if nonzero == 0:
        return {"estimated_depth": 0, "nonzero_samples": 0, "windows_read": windows}
    if min_tz >= 16:
        depth = 16
    elif min_tz >= 8:
        depth = 24
    else:
        depth = 32
    reading: dict[str, Any] = {
        "estimated_depth": depth,
        "nonzero_samples": nonzero,
        "windows_read": windows,
        "near_grid_share": float("nan"),
        "lattice_step": float("nan"),
    }
    if depth == 24:
        # The int32 is left-justified: a 24-bit sample is its top 24 bits.
        reading.update(lattice_reading(np.concatenate(kept) >> 8))
    return reading


class BitDepthDetector(QualityDetector):
    """Checks true bit depth (detects fake high-res)."""

    def detect(self, **kwargs: Any) -> dict[str, Any]:
        """Detect true bit depth.

        Args:
            filepath: Audio file (any format libsndfile opens).
            reported_depth: Bit depth reported by metadata.

        Returns:
            Dictionary with detection results: ``is_fake_high_res`` when the
            samples use fewer bits than the container declares, and the
            ``estimated_depth`` (16, 24 or 32) they do use.
        """
        filepath: Path = kwargs["filepath"]
        reported_depth: int = kwargs["reported_depth"]
        if reported_depth <= 16:
            return {"is_fake_high_res": False, "estimated_depth": reported_depth}

        try:
            reading = estimate_true_depth(filepath)
        except Exception as e:
            logger.warning(f"Bit depth detection failed for {filepath.name}: {e}")
            return {
                "is_fake_high_res": False,
                "estimated_depth": reported_depth,
                "details": "Analysis failed",
            }

        estimated = reading["estimated_depth"]
        if estimated == 0:
            # Nothing but digital silence in every window: no bits to read.
            return {
                "is_fake_high_res": False,
                "estimated_depth": reported_depth,
                "details": "No non-silent audio in the windows read; depth not assessed",
            }
        is_padded = estimated < reported_depth
        evidence = "padding" if is_padded else ""
        if not is_padded and estimated == 24:
            # 16-bit content whose low byte is not zero (2.7.0): a gain lattice,
            # or a source dithered by a few LSB. Either one is 16-bit audio.
            if np.isfinite(reading["lattice_step"]):
                evidence = "gain"
            elif reading["near_grid_share"] >= NEAR_GRID_SHARE_BAR:
                evidence = "dither"
            if evidence:
                is_padded = True
                estimated = 16
        details = {
            "padding": f"{reported_depth}-bit file contains only {estimated}-bit data",
            "gain": (
                f"{reported_depth}-bit file holds 16-bit audio scaled by a gain: its "
                f"sample values sit on a lattice {reading['lattice_step']:.0f} steps apart"
            ),
            "dither": (
                f"{reported_depth}-bit file holds 16-bit audio with low-level dither: "
                f"{reading['near_grid_share']:.1%} of its loud samples are within "
                f"{_NEAR_GRID_LSB} steps of the 16-bit grid"
            ),
        }
        return {
            "is_fake_high_res": is_padded,
            "estimated_depth": estimated,
            "depth_evidence": evidence,
            "near_grid_share": reading["near_grid_share"],
            "lattice_step": reading["lattice_step"],
            "details": details.get(evidence, f"True {reported_depth}-bit"),
        }


class UpsamplingDetector(QualityDetector):
    """Detects sample rate upsampling."""

    def detect(self, **kwargs: Any) -> dict[str, Any]:
        """Detect sample rate upsampling.

        Args:
            cutoff_freq: Detected cutoff frequency (Hz).
            samplerate: File sampling rate (Hz).

        Returns:
            Dictionary with detection results.
        """
        cutoff_freq: float = kwargs["cutoff_freq"]
        samplerate: int = kwargs["samplerate"]
        if samplerate <= 48000:
            return {"is_upsampled": False, "suspected_original_rate": samplerate}

        is_upsampled = False
        suspected_rate = samplerate

        if cutoff_freq < 24000:
            # Typical CD cutoff (22.05k) or DAT (24k)
            is_upsampled = True
            suspected_rate = 44100 if cutoff_freq < 22500 else 48000

        return {
            "is_upsampled": is_upsampled,
            "suspected_original_rate": suspected_rate,
            "cutoff_freq": cutoff_freq,
        }


# ============================================================================
# QUALITY ANALYZER (ORCHESTRATOR)
# ============================================================================


class AudioQualityAnalyzer:
    """Orchestrates all quality detectors."""

    def __init__(self):
        """Initialize quality analyzer with all detectors."""
        # The three that share one traversal are held by their own type as well
        # as in the registry. Same objects, so a threshold set on one is the one
        # used — this is a second name, not a second detector. The registry is
        # typed to the base class, and the single-pass scan needs the concrete
        # methods (`result_from_counts`, `scan_chunk`, …); a cast would assert
        # what these attributes simply state.
        self.clipping = ClippingDetector()
        self.dc_offset = DCOffsetDetector()
        self.silence = SilenceDetector()

        self.detectors: dict[str, QualityDetector] = {
            "corruption": CorruptionDetector(),
            "clipping": self.clipping,
            "dc_offset": self.dc_offset,
            "silence": self.silence,
            "bit_depth": BitDepthDetector(),
            "upsampling": UpsamplingDetector(),
        }

    def analyze(
        self,
        filepath: Path,
        metadata: dict | None = None,
        cutoff_freq: float = 0.0,
        cache=None,
        on_substage: Callable[[str], None] | None = None,
        on_scan: Callable[[int, int], None] | None = None,
    ) -> dict[str, Any]:
        """Complete audio quality analysis of a file.

        PHASE 1 OPTIMIZATION: Uses AudioCache to avoid re-reading the file.

        Args:
            filepath: Path to audio file.
            metadata: File metadata (optional, for bit depth/samplerate).
            cutoff_freq: Cutoff frequency (optional, for upsampling).
            cache: Optional AudioCache instance for optimization.
            on_substage: Called with the name of each detector as it starts.
                This stage is the long one on a long track — three separate
                passes over the audio — so a caller showing progress needs to
                hear something between them. See ``analysis/progress.py``.
            on_scan: Called with ``(frames_done, frames_total)`` while the shared
                traversal runs — the position inside the longest single step.

        Returns:
            Dictionary with all quality analysis results.
        """
        # A no-op rather than a branch at every call site: this runs five times
        # per file and must cost nothing when nobody is listening.
        note = on_substage if on_substage is not None else _ignore_substage
        results = {}

        # 1. Check corruption first
        # If cache is provided and has data, skip corruption check (cache already loaded data)
        if cache is not None:
            logger.debug(f"Skipping corruption check for {filepath.name} - using cache")
            corruption_result = {
                "is_corrupted": False,
                "readable": True,
                "error": None,
                "frames_read": 0,  # Unknown but we have cache
                "partial_analysis": getattr(cache, "_is_partial", False),
            }
        else:
            corruption_result = self.detectors["corruption"].detect(filepath=filepath)

        results["corruption"] = corruption_result

        # If file is corrupted, cannot perform other analyses
        if corruption_result["is_corrupted"]:
            return self._get_empty_results(results, error_mode=False)

        # If partial_analysis but cache is provided, continue with partial data
        if corruption_result.get("partial_analysis") and cache is None:
            logger.warning(
                f"Cannot perform full quality analysis for {filepath.name} due to temporary read errors."
            )
            return self._get_empty_results(
                results, error_mode=True, error_msg="Partial analysis due to read errors"
            )
        elif corruption_result.get("partial_analysis") and cache is not None:
            logger.info(f"Proceeding with partial data analysis for {filepath.name} using cache")

        try:
            # No longer reading the full file here.
            # Detectors will read the file themselves in a memory-efficient way.

            # 3-5. Clipping, DC offset and silence — ONE traversal, not three.
            #
            # The three substage names are kept: they are the published contract
            # of --progress-events (1.14.1) and a caller should not have to care
            # that the engine stopped reading the file three times. They are
            # emitted TOGETHER, before the scan, because that is the truth now —
            # all three accumulate from the same blocks at the same moment.
            # Announcing them one after another would be a sequence that no
            # longer happens, and this stage got its substages in the first place
            # because a progress report that misstates where the time goes is
            # worth less than none.
            #
            # The gap this leaves is the scan itself, and the scan is what just
            # got three times shorter.
            for _step in ("clipping", "dc_offset", "silence"):
                note(_step)

            scanned = scan_quality_in_one_pass(
                filepath,
                self.clipping,
                self.dc_offset,
                self.silence,
                on_scan=on_scan,
                decoded=_complete_decode(cache),
            )

            if scanned is not None:
                results["clipping"] = scanned["clipping"]
                results["dc_offset"] = scanned["dc_offset"]
                results["silence"] = scanned["silence"]
            else:
                # The fallback is the code that shipped: three independent
                # passes, each with its own error handling, so one failing
                # detector still leaves the other two their answer.
                results["clipping"] = self.detectors["clipping"].detect(filepath=filepath)
                results["dc_offset"] = self.detectors["dc_offset"].detect(filepath=filepath)
                results["silence"] = self.detectors["silence"].detect(filepath=filepath)

            # 6. Fake High-Res detection
            note("bit_depth")
            reported_depth = self._get_reported_depth(metadata)
            results["bit_depth"] = self.detectors["bit_depth"].detect(
                filepath=filepath, reported_depth=reported_depth
            )

            # 7. Upsampling detection. For high-rate files (>48 kHz) we use the
            # robust spectral test in `hires.detect_upsampling` — a hard cliff at
            # the original Nyquist with a *digital-silence* floor above it — instead
            # of the naive "cutoff < 24 kHz" heuristic, which would flag genuine
            # hi-res that simply rolls off early. Needs the decoded audio (from the
            # shared cache); falls back to the metadata-only detector if unavailable.
            try:
                info = sf.info(str(filepath))
                reported_rate = info.samplerate
            except Exception:
                reported_rate = self._get_reported_rate(metadata, 0)

            note("upsampling")
            results["upsampling"] = self._detect_upsampling(
                filepath, reported_rate, cutoff_freq, cache
            )

        except Exception as e:
            logger.error(f"Error analyzing quality for {filepath.name}: {e}")
            return self._get_empty_results(results, error_mode=True, error_msg=str(e))

        return results

    def _detect_upsampling(
        self, filepath: Path, samplerate: int, cutoff_freq: float, cache
    ) -> dict[str, Any]:
        """Robust upsampling detection: spectral cliff + silent floor (>48 kHz only).

        Uses the decoded audio (shared cache, else a direct read) to run
        :func:`hires.detect_upsampling`. Falls back to the naive metadata-only
        detector if no audio is available or the rate is <=48 kHz.
        """
        from .hires import detect_upsampling

        if samplerate <= 48000:
            return self.detectors["upsampling"].detect(
                cutoff_freq=cutoff_freq, samplerate=samplerate
            )
        try:
            if cache is not None:
                audio, sr = cache.get_full_audio()
            else:
                audio, sr = sf.read(str(filepath), dtype="float32")
            spectral = detect_upsampling(audio, sr or samplerate)
            return {
                "is_upsampled": spectral["is_upsampled"],
                "suspected_original_rate": spectral["suspected_original_rate"],
                "cutoff_freq": cutoff_freq,
                "floor_above_db": spectral["floor_above_db"],
            }
        except Exception as e:
            logger.warning(f"Spectral upsampling detection failed for {filepath.name}: {e}")
            return self.detectors["upsampling"].detect(
                cutoff_freq=cutoff_freq, samplerate=samplerate
            )

    def _get_reported_depth(self, metadata: dict | None) -> int:
        """Extract reported bit depth from metadata.

        Args:
            metadata: File metadata.

        Returns:
            Reported bit depth (default 16).
        """
        if metadata and "bit_depth" in metadata:
            try:
                return int(metadata["bit_depth"])
            except (ValueError, TypeError):
                pass
        return 16

    def _get_reported_rate(self, metadata: dict | None, default_rate: int) -> int:
        """Extract reported sample rate from metadata.

        Args:
            metadata: File metadata.
            default_rate: Default sample rate.

        Returns:
            Reported sample rate.
        """
        if metadata and "sample_rate" in metadata:
            try:
                return int(metadata["sample_rate"])
            except (ValueError, TypeError):
                pass
        return default_rate

    def _get_empty_results(
        self, results: dict, error_mode: bool = False, error_msg: str = ""
    ) -> dict:
        """Generate empty or error results.

        Args:
            results: Existing results dictionary.
            error_mode: Whether this is an error case.
            error_msg: Error message if applicable.

        Returns:
            Results dictionary with defaults.
        """
        severity = "error" if error_mode else "unknown"

        defaults = {
            "clipping": {
                "has_clipping": False,
                "clipping_percentage": 0.0,
                "severity": severity,
            },
            "dc_offset": {
                "has_dc_offset": False,
                "dc_offset_value": 0.0,
                "severity": severity,
            },
            "silence": {"has_silence_issue": False, "issue_type": severity},
            "bit_depth": {"is_fake_high_res": False, "estimated_depth": 0},
            "upsampling": {"is_upsampled": False, "suspected_original_rate": 0},
        }

        for key, value in defaults.items():
            if key not in results:
                results[key] = value

        if error_mode and "corruption" not in results:
            results["corruption"] = {"is_corrupted": True, "error": error_msg}

        return results


def _complete_decode(cache: Any) -> np.ndarray | None:
    """The whole file as the cache decoded it, or None if it holds no complete decode."""
    loaded = getattr(cache, "complete_audio_if_loaded", None)
    held = loaded() if callable(loaded) else None
    return None if held is None else held[0]


# ============================================================================
# BACKWARD COMPATIBILITY FUNCTIONS
# ============================================================================


def analyze_audio_quality(
    filepath: Path,
    metadata: dict | None = None,
    cutoff_freq: float = 0.0,
    cache=None,
    on_substage: Callable[[str], None] | None = None,
    on_scan: Callable[[int, int], None] | None = None,
) -> dict[str, Any]:
    """Complete audio quality analysis (backward compatibility wrapper).

    PHASE 1 OPTIMIZATION: Supports AudioCache parameter.
    """
    analyzer = AudioQualityAnalyzer()
    return analyzer.analyze(
        filepath=filepath,
        metadata=metadata,
        cutoff_freq=cutoff_freq,
        cache=cache,
        on_substage=on_substage,
        on_scan=on_scan,
    )
