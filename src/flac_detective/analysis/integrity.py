"""The FLAC stream's own checksum: does the decoded audio match what was encoded?

Every FLAC encoder can write, in the STREAMINFO block, the MD5 of the audio it
was given — the raw interleaved samples, little-endian, signed, in as many
bytes per sample as the bit depth needs. Decoding the file and hashing the
samples the same way says whether the audio that comes out is the audio that
went in. A mismatch means the stream was damaged after it was encoded (a bad
copy, a truncated download, a disk error, a tool that rewrote frames), or that
it was assembled by something that did not keep its own promise.

**This is integrity, not authenticity, and it never enters the verdict.** A
transcode of an MP3 carries a perfectly valid MD5 — of the decoded MP3 — and a
genuine rip with one flipped bit carries a wrong one. The check answers a
different question from every rule of this engine, so it is reported beside
the verdict, never inside it.

Possible answers (``md5_check``):

* ``verified`` — the decoded audio hashes to the stored MD5;
* ``mismatch`` — it does not: the file's audio is not the audio it was made from;
* ``not_set`` — the encoder wrote zeros (allowed by the format, some tools do);
* ``not_checked`` — not a FLAC, a partial read, or a sample format this check
  does not hash (wider than 24 bits, read through ffmpeg): nothing is claimed.

The samples are taken from the decode every rule already shares, so the check
costs one hash and no second read. Hashed in chunks, to stay small in memory.
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from .audio_cache import AudioCache

logger = logging.getLogger(__name__)

VERIFIED = "verified"
MISMATCH = "mismatch"
NOT_SET = "not_set"
NOT_CHECKED = "not_checked"

_CHUNK_FRAMES = 1 << 18
_BYTES_PER_SAMPLE = {8: 1, 16: 2, 24: 3}
# Little-endian integer of the same width, where NumPy has one.
_NARROW = {1: "<i1", 2: "<i2"}


def _pcm_bytes(chunk: np.ndarray, bits: int) -> bytes:
    """Interleaved little-endian signed PCM of ``chunk`` (float in [-1, 1))."""
    ints = np.rint(chunk * float(1 << (bits - 1))).astype("<i4")
    width = _BYTES_PER_SAMPLE[bits]
    if width == 4:  # pragma: no cover - not in _BYTES_PER_SAMPLE
        return ints.tobytes()
    if width in _NARROW:
        # The low bytes of each int32 are the same integer narrowed: one
        # contiguous copy instead of a byte-by-byte one.
        return ints.astype(_NARROW[width]).tobytes()
    # Keep the low `width` bytes of each little-endian int32: sign included,
    # since two's complement truncates to two's complement.
    as_bytes = ints.reshape(-1, 1).view(np.uint8)[:, :width]
    return as_bytes.tobytes()


def streaminfo_md5_check(filepath: Path, cache: AudioCache | None) -> str:
    """Compare the STREAMINFO MD5 of ``filepath`` with its decoded audio.

    Args:
        filepath: The ORIGINAL file (its header is read here).
        cache: The analysis cache holding the decode of the same audio.

    Returns:
        One of ``verified``, ``mismatch``, ``not_set``, ``not_checked``.
    """
    if Path(filepath).suffix.lower() != ".flac" or cache is None:
        return NOT_CHECKED
    try:
        from mutagen.flac import FLAC

        info = FLAC(filepath).info
        stored = int(info.md5_signature)
        bits = int(info.bits_per_sample)
    except Exception as exc:  # noqa: BLE001 - an unreadable header claims nothing
        logger.debug("MD5 check: header unreadable for %s: %s", filepath, exc)
        return NOT_CHECKED
    if stored == 0:
        return NOT_SET
    if bits not in _BYTES_PER_SAMPLE:
        return NOT_CHECKED
    loaded = cache.complete_audio_if_loaded()
    if loaded is None:
        return NOT_CHECKED
    data = np.asarray(loaded[0])
    if data.ndim == 1:
        data = data.reshape(-1, 1)
    digest = hashlib.md5(usedforsecurity=False)
    for start in range(0, len(data), _CHUNK_FRAMES):
        digest.update(_pcm_bytes(data[start : start + _CHUNK_FRAMES], bits))
    computed = int.from_bytes(digest.digest(), "big")
    if computed == stored:
        return VERIFIED
    logger.warning("MD5 MISMATCH %s: the decoded audio is not the audio that was encoded", filepath)
    return MISMATCH
