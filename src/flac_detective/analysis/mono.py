"""The mono mix of a decoded file: ``np.mean(data, axis=1)``, computed once.

Seven places take the mean of the channels, five of them over the whole file,
and ``np.mean`` along the short axis of a ``(frames, channels)`` array is slow:
it walks the frames one at a time. Adding the channel columns and dividing is
the same arithmetic done a column at a time, so it gives the same array bit
for bit while the channels are fewer than eight. From eight on NumPy sums in
pairs, and the plain call is kept.

``shared_mono`` keeps the mix of one array for as long as that array lives, so
the rules that each mixed the whole file down share one. The mix is returned
read-only: every caller reads it, and one that wrote to it would be writing to
the others' input.
"""

from __future__ import annotations

import threading
import weakref

import numpy as np

# NumPy adds fewer than eight values in order and switches to pairwise
# summation from eight.
_SEQUENTIAL_SUM_BELOW = 8

_lock = threading.Lock()
_held: tuple[weakref.ReferenceType[np.ndarray], np.ndarray] | None = None


def mono_mix(data: np.ndarray) -> np.ndarray:
    """``np.mean(data, axis=1)`` for a 2-D array, bit for bit, faster for 2 to 7 channels."""
    if (
        data.ndim != 2
        or data.dtype.kind != "f"
        or data.dtype.itemsize < np.dtype(np.float32).itemsize
        or not 2 <= data.shape[1] < _SEQUENTIAL_SUM_BELOW
    ):
        mean: np.ndarray = np.mean(data, axis=1)
        return mean
    mix: np.ndarray = data[:, 0] + data[:, 1]
    for channel in range(2, data.shape[1]):
        mix += data[:, channel]
    mix /= data.shape[1]
    return mix


def shared_mono(data: np.ndarray) -> np.ndarray:
    """``mono_mix(data)``, read-only, computed once while ``data`` is alive.

    For the whole-file callers, which all hand over the same decoded array.
    """
    global _held
    with _lock:
        if _held is not None and _held[0]() is data:
            return _held[1]
    mix = mono_mix(data)
    mix.flags.writeable = False
    try:
        reference = weakref.ref(data, _forget)
    except TypeError:  # not weak-referenceable: nothing is kept
        return mix
    with _lock:
        _held = (reference, mix)
    return mix


def _forget(reference: weakref.ReferenceType[np.ndarray]) -> None:
    """Drop the kept mix when its source array is released."""
    global _held
    with _lock:
        if _held is not None and _held[0] is reference:
            _held = None
