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

``sampled_row_median`` is for the callers that keep one median in every few
bins (the codec grids hold it in between). Computing the bins in between only
to drop them was the largest single cost of an analysis. A window of
``2 * every + 1`` or ``4 * every + 1`` bins centred on a multiple of ``every``
is two or four whole blocks of ``every`` bins and one more bin, so the blocks
are sorted once, by a sorting network applied to every block of every row at
the same time, and each median is selected from the sorted blocks: the k-th
smallest of two sorted lists is the smallest, over the ways of splitting k
between them, of the larger of the two heads. Still a selection, never an
average, so still the same array bit for bit as ``row_median(...)[:, ::every]``
(the two can differ only in the sign of a zero, when a row holds both; the
callers pass magnitudes).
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
    if size == len(_MEDIAN_9_INPUTS):
        # Nine shifted copies of the rows and a median network across them:
        # the middle value of each window, selected, for every bin at once.
        # A few rows at a time, so that the nine copies stay in the cache.
        selected = np.empty_like(a)
        planes = np.empty((size, min(_ROWS_AT_ONCE, rows), cols), dtype=a.dtype)
        for start in range(0, rows, _ROWS_AT_ONCE):
            count = min(_ROWS_AT_ONCE, rows - start)
            held = planes[:, :count]
            for k in range(size):
                held[k] = padded[start : start + count, k : k + cols]
            _compare_exchange(held, _MEDIAN_9, _MEDIAN_9_KEEPS)
            selected[start : start + count] = held[size // 2]
        return selected
    flat = median_filter(padded.ravel(), size=size, mode="nearest")
    filtered: np.ndarray = np.ascontiguousarray(
        flat.reshape(rows, cols + 2 * pad)[:, pad : pad + cols]
    )
    return filtered


# Batcher's odd-even sorting networks, as (low, high) compare-exchange pairs:
# four inputs, eight inputs, and the merge of two sorted runs of eight.
_SORT_4 = ((0, 1), (2, 3), (0, 2), (1, 3), (1, 2))
_SORT_8 = (
    *((0, 1), (2, 3), (0, 2), (1, 3), (1, 2)),
    *((4, 5), (6, 7), (4, 6), (5, 7), (5, 6)),
    *((0, 4), (2, 6), (2, 4), (1, 5), (3, 7), (3, 5), (1, 2), (3, 4), (5, 6)),
)
_MERGE_8_8 = (
    *((0, 8), (4, 12), (4, 8), (2, 10), (6, 14), (6, 10), (2, 4), (6, 8), (10, 12)),
    *((1, 9), (5, 13), (5, 9), (3, 11), (7, 15), (7, 11), (3, 5), (7, 9), (11, 13)),
    *((1, 2), (3, 4), (5, 6), (7, 8), (9, 10), (11, 12), (13, 14)),
)


# (window, step) pairs the networks above serve: two runs of 4 or 8, four of 8.
_SAMPLED_SHAPES = ((9, 4), (17, 8), (33, 8))


# The 19-exchange median-of-nine network (Paeth; Smith): after it, input 4 holds
# the median. Each pair is (where the smaller goes, where the larger goes).
_MEDIAN_9_INPUTS = range(9)
_MEDIAN_9 = (
    *((1, 2), (4, 5), (7, 8), (0, 1), (3, 4), (6, 7), (1, 2), (4, 5), (7, 8)),
    *((0, 3), (5, 8), (4, 7), (3, 6), (1, 4), (2, 5), (4, 7), (4, 2), (6, 4), (4, 2)),
)


def _outputs_read_later(
    network: tuple[tuple[int, int], ...], wanted: int
) -> tuple[tuple[bool, bool], ...]:
    """For each exchange, whether its smaller and its larger output are ever read.

    Only one output of the whole network is wanted, so about a third of the
    minima and maxima feed nothing and need not be computed.
    """
    live = {wanted}
    keeps: list[tuple[bool, bool]] = []
    for low, high in reversed(network):
        keep = (low in live, high in live)
        keeps.append(keep)
        if keep[0] or keep[1]:
            live.discard(low)
            live.discard(high)
            live.update((low, high))
    return tuple(reversed(keeps))


_MEDIAN_9_KEEPS = _outputs_read_later(_MEDIAN_9, 4)

# Rows put through a network in one go, so that its planes stay in the cache.
# Measured on 1024 rows of 651 bins: all at once, the median of nine is no
# faster than the filter it replaces and the sampled median of 33 takes twice
# as long as 256 rows at a time.
_ROWS_AT_ONCE = 256


def _compare_exchange(
    planes: np.ndarray,
    network: tuple[tuple[int, int], ...],
    keeps: tuple[tuple[bool, bool], ...] | None = None,
) -> None:
    """Run a compare-exchange network over the first axis of ``planes``, in place.

    Each pair leaves the smaller value in its first plane and the larger in its
    second. ``keeps`` says, pair by pair, which of the two is read afterwards;
    the other is left as it was.
    """
    low = np.empty_like(planes[0])
    for index, (i, j) in enumerate(network):
        keep_low, keep_high = keeps[index] if keeps is not None else (True, True)
        if keep_low and keep_high:
            np.minimum(planes[i], planes[j], out=low)
            np.maximum(planes[i], planes[j], out=planes[j])
            planes[i][...] = low
        elif keep_low:
            np.minimum(planes[i], planes[j], out=planes[i])
        elif keep_high:
            np.maximum(planes[i], planes[j], out=planes[j])


def _kth_of_two_sorted(a: np.ndarray, b: np.ndarray, k: int) -> np.ndarray:
    """The k-th smallest (1-based) of two sorted runs laid along the first axis."""
    n = a.shape[0]
    best: np.ndarray | None = None
    scratch = np.empty_like(a[0])
    for i in range(max(0, k - n), min(k, n) + 1):  # i taken from a, k - i from b
        if i == 0:
            head = b[k - 1]
        elif i == k:
            head = a[k - 1]
        else:
            head = np.maximum(a[i - 1], b[k - i - 1], out=scratch)
        best = head.copy() if best is None else np.minimum(best, head, out=best)
    assert best is not None  # noqa: S101 - the range above is never empty
    return best


def sampled_row_median(values: np.ndarray, size: int, every: int) -> np.ndarray:
    """``row_median(values, size)[:, ::every]`` without the medians in between.

    Args:
        values: A 2-D array. Each row is filtered on its own.
        size: Window length along the rows.
        every: Keep the median centred on every ``every``-th bin, from bin 0.

    Returns:
        An array of ``ceil(columns / every)`` columns, same dtype as ``values``.
    """
    a = np.asarray(values)
    if (
        a.ndim != 2
        or a.size == 0
        or (size, every) not in _SAMPLED_SHAPES
        or not np.isfinite(a).all()
    ):
        return np.ascontiguousarray(row_median(a, size)[:, ::every])
    if a.shape[0] > _ROWS_AT_ONCE:
        sampled = np.empty((a.shape[0], -(-a.shape[1] // every)), dtype=a.dtype)
        for start in range(0, a.shape[0], _ROWS_AT_ONCE):
            sampled[start : start + _ROWS_AT_ONCE] = _sampled_rows(
                a[start : start + _ROWS_AT_ONCE], size, every
            )
        return sampled
    return _sampled_rows(a, size, every)


def _sampled_rows(a: np.ndarray, size: int, every: int) -> np.ndarray:
    """``sampled_row_median`` for a few finite rows of a shape the networks serve."""
    runs = (size - 1) // every
    rows, cols = a.shape
    centres = -(-cols // every)
    pad = size // 2
    blocks = centres + runs + 1
    padded = np.empty((rows, blocks * every), dtype=a.dtype)
    padded[:, :pad] = a[:, :1]
    padded[:, pad : pad + cols] = a
    padded[:, pad + cols :] = a[:, -1:]
    # planes[k] holds bin k of every block: (every, rows, blocks).
    planes = np.ascontiguousarray(padded.reshape(rows, blocks, every).transpose(2, 0, 1))
    # The bin after the last whole block of each window, before the sort moves it.
    extra = planes[0, :, runs : runs + centres].copy()
    _compare_exchange(planes, _SORT_4 if every == 4 else _SORT_8)
    if runs == 2:
        first, second = planes[:, :, :centres], planes[:, :, 1 : centres + 1]
    else:
        # Sorted runs of 16: block j merged with block j + 1.
        merged = np.empty((2 * every, rows, centres + 2), dtype=a.dtype)
        merged[:every] = planes[:, :, : centres + 2]
        merged[every:] = planes[:, :, 1 : centres + 3]
        _compare_exchange(merged, _MERGE_8_8)
        first, second = merged[:, :, :centres], merged[:, :, 2:]
    # The median of the two runs and the extra bin: the extra bin, held between
    # the two middle values of the runs.
    half = runs * every // 2
    lower = _kth_of_two_sorted(first, second, half)
    upper = _kth_of_two_sorted(first, second, half + 1)
    np.minimum(extra, upper, out=upper)
    np.maximum(lower, upper, out=upper)
    return upper
