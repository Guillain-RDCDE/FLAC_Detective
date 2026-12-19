"""Process-wide cache of Hann windows, keyed by size.

Both getters share ONE dictionary keyed only by the window length, so whichever
of ``scipy.signal.windows.hann`` or ``numpy.hanning`` fills a size first is what
every later caller of either getter receives. The two differ by up to 4.4e-16
per sample. Rule 7's 30 s music segment and the spectrum pass's 30 s window are
the same length, so on files over 90 s Rule 7 already gets the scipy window.
Separating the keys is therefore a measured change to the engine (last-digit
floats move), not a refactor: leave the shared dictionary alone unless a
before/after pass on labelled files is part of the change.

**Bounded since 2.7.0.** The dictionary used to keep every size it was ever
asked for, for the life of the process, and the sizes are not a small fixed
set: Rule 7 asks for the exact length of each file's concatenated silences, and
the spectrum pass for the length of a file shorter than its window. A pool
worker that analysed a few thousand files kept a few thousand windows of up to
a few million samples each — memory that nothing would read again, growing
for as long as the run lasted. Two changes, and neither moves a value a file
reads:

* ``get_hanning_window`` (Rule 7) still answers from the dictionary when the
  size is there, so the scipy window keeps reaching Rule 7 exactly as
  described above, but it no longer stores the sizes it computes itself. A
  stored one could only ever be read back by a later file whose silences
  happen to add up to the same length to the sample.
* The dictionary keeps at most ``MAX_CACHED_BYTES`` of windows and forgets the
  least recently used first. One file's spectrum pass needs well under a tenth
  of it even at 192 kHz, so nothing a file stores is forgotten before that same
  file has read it.
"""

import logging
from collections import OrderedDict

import numpy as np
from scipy import signal

logger = logging.getLogger(__name__)

# Upper bound on the memory the cache may hold, in bytes.
MAX_CACHED_BYTES = 256 * 1024 * 1024

# Global window cache, least recently used first.
_window_cache: "OrderedDict[int, np.ndarray]" = OrderedDict()


def _lookup(size: int) -> np.ndarray | None:
    window = _window_cache.get(size)
    if window is not None:
        _window_cache.move_to_end(size)
    return window


def _store(size: int, window: np.ndarray) -> None:
    _window_cache[size] = window
    total = sum(w.nbytes for w in _window_cache.values())
    while total > MAX_CACHED_BYTES and len(_window_cache) > 1:
        _old_size, evicted = _window_cache.popitem(last=False)
        total -= evicted.nbytes


def get_hann_window(size: int) -> np.ndarray:
    """Get cached Hann window of specified size.

    PHASE 2 OPTIMIZATION: Windows are calculated once and cached.

    Args:
        size: Window size in samples

    Returns:
        Hann window array
    """
    window = _lookup(size)
    if window is None:
        logger.debug(f"⚡ WINDOW CACHE: Creating Hann window of size {size}")
        window = signal.windows.hann(size)
        _store(size, window)
    else:
        logger.debug(f"⚡ WINDOW CACHE: Using cached Hann window of size {size}")
    return window


def get_hanning_window(size: int) -> np.ndarray:
    """Get a Hanning window (alias for Hann), from the cache when it is there.

    A size found in the cache is answered from it, whichever getter stored it.
    A size that is not is computed and NOT stored: see the module docstring.

    Args:
        size: Window size in samples

    Returns:
        Hanning window array
    """
    window = _lookup(size)
    if window is None:
        logger.debug(f"⚡ WINDOW CACHE: Creating Hanning window of size {size} (not stored)")
        return np.hanning(size)
    logger.debug(f"⚡ WINDOW CACHE: Using cached Hanning window of size {size}")
    return window
