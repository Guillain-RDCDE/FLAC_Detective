"""Running median along the rows of a 2-D array, exactly as ndimage computes it.

``scipy.ndimage.median_filter(a, size=(1, s), mode="nearest")`` is the local
reference of the hole detectors (Rules 13 and 16 and the codec grids): each bin
is compared with the median of its own neighbourhood on the same row. Called
with a 2-D footprint, ndimage runs its general N-dimensional rank filter, which
selects every output from scratch. Measured on a 9-minute track, that one call
was 80 % of the whole analysis — 630 calls, 7.9 s out of 9.8 s.

A 1-D array goes through ndimage's dedicated 1-D rank filter instead, which
keeps the window sorted as it slides and is ten to fifteen times faster. So the
rows are laid end to end, each padded with its own edge values, and filtered in
one 1-D call. The padding is at least half a window on each side, so no window
centred on a real element ever reaches into the neighbouring row, and the
padded values are the ones ``mode="nearest"`` would have used. A median is a
selected element, not a computed one, so the output is the same array bit for
bit — checked against the 2-D call on random arrays, float32 and float64, with
ties, odd and even windows and rows shorter than the window
(``tests/test_speed_paths.py``).

A non-finite input goes to the 2-D call unchanged: how a rank filter orders NaN
is an implementation detail, and the two paths are not promised to agree on it.
"""

from __future__ import annotations

import numpy as np
from scipy.ndimage import median_filter


def row_median(values: np.ndarray, size: int) -> np.ndarray:
    """``median_filter(values, size=(1, size), mode="nearest")``, computed faster.

    Args:
        values: A 2-D array. Each row is filtered on its own.
        size: Window length along the rows (any positive int, even included).

    Returns:
        An array of the same shape and dtype as ``values``.
    """
    a = np.asarray(values)
    if a.ndim != 2 or a.size == 0 or size <= 1 or not np.isfinite(a).all():
        result: np.ndarray = median_filter(a, size=(1, size), mode="nearest")
        return result
    rows, cols = a.shape
    pad = size // 2
    padded = np.pad(a, ((0, 0), (pad, pad)), mode="edge")
    flat = median_filter(padded.ravel(), size=size, mode="nearest")
    filtered: np.ndarray = np.ascontiguousarray(
        flat.reshape(rows, cols + 2 * pad)[:, pad : pad + cols]
    )
    return filtered
