"""The worker pool, its in-process fallback, and the progress-event channel."""

import json
import logging
import multiprocessing
import os
import sys
import threading
from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor, as_completed
from concurrent.futures.process import BrokenProcessPool
from contextlib import contextmanager, nullcontext
from pathlib import Path
from typing import Any

from ..analysis import FLACAnalyzer
from ..analysis.diagnostic_tracker import get_tracker
from ..analysis.progress import ProgressCallback, ProgressEvent, emit, install_queue_sink
from ..config import analysis_config
from ..result_cache import ResultCache, file_identity, options_key
from ..tracker import ProgressTracker
from . import console as _console
from .console import log_formatted_result
from .discovery import add_non_flac_results

logger = logging.getLogger(__name__)


class ScanInterrupted(KeyboardInterrupt):
    """Ctrl-C during the analysis, with where the progress was saved."""

    def __init__(self, progress_file: Path | None):
        """``progress_file`` is None when nothing was saved."""
        super().__init__()
        self.progress_file = progress_file


@contextmanager
def progress_event_writer(dest: str | None) -> Iterator[ProgressCallback | None]:
    """Yield a callable writing one JSON object per line to ``dest``, or ``None``.

    ``dest`` is ``None`` (the feature is off and nothing is created), ``-`` for
    stderr, or a path. stderr rather than stdout because stdout already carries
    the report under ``--format json`` and that stream has to stay parseable —
    the same rule the banner obeys.

    Every line is flushed: a consumer reading this pipe wants the event now, and
    a block-buffered stream would hand it six at once when the file is over,
    which is the very problem this exists to solve. ASCII-escaped (json.dumps'
    default) so no console encoding can break a line — a filename outside the
    console codepage crashed the CLI once already.
    """
    if dest is None:
        yield None
        return

    stream: Any
    if dest == "-":
        stream, close = sys.stderr, False
    else:
        try:
            # Line-buffered and UTF-8: the bytes are ASCII either way, and a
            # reader tailing the file sees each event as it happens.
            # Closed by this context manager after the last event.
            stream, close = open(dest, "w", encoding="utf-8", buffering=1), True  # noqa: SIM115
        except OSError as exc:
            # A destination that cannot be written is a mistake in the command,
            # not a reason to analyse a library and then fail: say so and stop.
            raise SystemExit(f"--progress-events: cannot write to {dest}: {exc}") from None

    def write(event: ProgressEvent) -> None:
        stream.write(json.dumps(event.as_dict()) + "\n")
        stream.flush()

    try:
        yield write
    finally:
        if close:
            stream.close()


@contextmanager
def worker_event_channel(
    on_event: ProgressCallback | None,
) -> Iterator[tuple[Callable[..., None] | None, tuple]]:
    """Carry progress events from pool workers back into this process.

    Yields the ``(initializer, initargs)`` pair for ``ProcessPoolExecutor``.
    With no consumer that pair is ``(None, ())`` and nothing whatsoever is
    built — no manager, no queue, no thread — so an ordinary scan is byte for
    byte the run it was before this feature existed.

    A manager queue rather than a plain ``multiprocessing.Queue``: its proxy is
    picklable by contract, which is what sending it through the pool's
    initargs needs on spawn platforms. It is bound once per worker by
    :func:`install_queue_sink`, so nothing extra is pickled per file.
    """
    if on_event is None:
        yield None, ()
        return

    manager = multiprocessing.Manager()
    queue = manager.Queue()

    def drain() -> None:
        # None is the sentinel, not a unique object(): the queue pickles what
        # goes through it, so identity does not survive the trip and `is` on a
        # sentinel object would never match. An event is never None.
        while True:
            try:
                item = queue.get()
            except (EOFError, OSError):  # BrokenPipeError is an OSError
                return
            if item is None:
                return
            try:
                on_event(item)
            except Exception as exc:  # a closed pipe downstream, typically
                logger.debug("Progress writer raised (%s); dropping the event", exc)

    thread = threading.Thread(target=drain, name="fd-progress-drain", daemon=True)
    thread.start()
    try:
        yield install_queue_sink, (queue,)
    finally:
        try:
            queue.put(None)
            thread.join(timeout=5)
        except Exception as exc:  # pragma: no cover - manager already gone
            logger.debug("Progress channel shutdown: %s", exc)
        manager.shutdown()


# The thread pools of the numeric libraries, one variable per library. Each
# worker process is single-threaded on purpose: the pool already puts one
# worker on each core, and a library that starts one thread per core inside
# EVERY worker multiplies the threads by the number of workers. Eight workers
# on an eight-core machine were running up to 64 BLAS/OpenMP/torch threads
# fighting for eight cores — the oversubscription that made a 24-worker run
# slower than an 8-worker one. torch reads OMP_NUM_THREADS for its intra-op
# pool, so the same variable pins the CNN.
_THREAD_POOL_VARIABLES = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
)


@contextmanager
def single_threaded_workers() -> Iterator[None]:
    """Make the worker processes started inside this block single-threaded.

    Workers inherit the environment of the parent at the moment they start, and
    the libraries read these variables when they are first imported, which in a
    spawned worker is after this point. Spawned on every platform for that
    reason: Windows and macOS spawn anyway, and a forked Linux worker would
    inherit the thread pools the parent's numpy had already sized. A value the user has set already is
    left alone — that is a decision, not a default — and the parent's own
    environment is restored on the way out.
    """
    saved = {name: os.environ.get(name) for name in _THREAD_POOL_VARIABLES}
    for name, value in saved.items():
        if value is None:
            os.environ[name] = "1"
    try:
        yield
    finally:
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)


def analyze_batch(
    files: list[Path],
    analyzer: Any,
    workers: int,
    on_event: ProgressCallback | None = None,
    should_stop: Callable[[], bool] | None = None,
    result_cache: ResultCache | None = None,
) -> Iterator[tuple[Path, dict]]:
    """Yield ``(path, result)`` for each file, in a pool or in this process.

    With a ``result_cache``, a file it already knows (unchanged, same engine,
    same options) is answered from it first, without being analysed, and every
    file that is analysed is offered to it afterwards. Such a file still gets
    its ``done`` progress event, the one every consumer waits for.

    ``workers <= 1`` runs here: no pool to break, and the heavy stack is imported
    once instead of once per worker. That is the fallback path, and it is also
    what ``--workers 1`` gives anyone whose machine cannot spawn workers at all.

    Args:
        files: Files to analyse.
        analyzer: The analyzer; must be picklable when ``workers > 1``.
        workers: Process count. 1 or less means in-process.
        on_event: Per-stage progress consumer (issue #11), or None for none. In
            process the analyzer is handed the callback; in the pool the events
            come back over a queue, because a callback does not cross a process.
        should_stop: Polled before each file (in process) or after each result
            (pooled). When it answers True the batch ends: queued files are
            cancelled and in-flight ones are left to finish. The GUI's cancel.
        result_cache: Verdicts of unchanged files, or None to analyse everything.

    Yields:
        ``(path, result)`` pairs, in completion order when pooled.
    """
    if result_cache is None:
        yield from _analyze_uncached(files, analyzer, workers, on_event, should_stop)
        return
    pending = []
    before = {}  # what each file was ahead of its analysis
    for path in files:
        if should_stop is not None and should_stop():
            return
        cached = result_cache.get(path)
        if cached is None:
            before[path] = file_identity(path)
            pending.append(path)
            continue
        emit("done", path, on_event)
        yield path, cached
    for path, result in _analyze_uncached(pending, analyzer, workers, on_event, should_stop):
        result_cache.put(path, result, before[path])
        yield path, result


def _analyze_uncached(
    files: list[Path],
    analyzer: Any,
    workers: int,
    on_event: ProgressCallback | None,
    should_stop: Callable[[], bool] | None,
) -> Iterator[tuple[Path, dict]]:
    """``analyze_batch`` without a cache: every file is analysed."""
    if workers <= 1:
        for path in files:
            if should_stop is not None and should_stop():
                return
            # The call keeps its old shape when the feature is off, so anything
            # duck-typed as an analyzer elsewhere is unaffected by this argument.
            if on_event is None:
                yield path, analyzer.analyze_file(path)
            else:
                yield path, analyzer.analyze_file(path, on_progress=on_event)
        return
    with (
        single_threaded_workers(),
        worker_event_channel(on_event) as (initializer, initargs),
        ProcessPoolExecutor(
            max_workers=workers,
            initializer=initializer,
            initargs=initargs,
            mp_context=multiprocessing.get_context("spawn"),
        ) as executor,
    ):
        futures = {executor.submit(analyzer.analyze_file, f): f for f in files}
        for future in as_completed(futures):
            if should_stop is not None and should_stop():
                executor.shutdown(wait=False, cancel_futures=True)
                return
            yield futures[future], future.result()


def process_flac_files(
    files_to_process: list[Path],
    tracker: ProgressTracker,
    analyzer: FLACAnalyzer,
    advanced: bool = False,
    on_event: ProgressCallback | None = None,
    result_cache: ResultCache | None = None,
):
    """Process FLAC files with multi-processing and rich progress.

    Falls back to this process if the worker pool dies. See ``run`` below.

    Args:
        files_to_process: List of FLAC files to analyze.
        tracker: Progress tracker instance.
        analyzer: FLAC analyzer instance.
        advanced: Pass-through to the per-file console line (show score or not).
        on_event: Per-stage progress consumer (``--progress-events``), or None.
        result_cache: Verdicts of unchanged files (see ``result_cache``), or None.
    """
    total_files = len(files_to_process)

    # Use Rich Progress if available. Read from the console module at call time
    # so a test can switch Rich off in one place.
    progress_ctx: Any
    if _console.HAS_RICH:
        from rich.progress import (
            BarColumn,
            Progress,
            SpinnerColumn,
            TaskProgressColumn,
            TextColumn,
            TimeRemainingColumn,
        )

        progress_ctx = Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            TimeRemainingColumn(),
            console=_console.console,
        )
    else:
        progress_ctx = nullcontext()

    processed_count = 0
    done: set[Path] = set()

    def consume(files: list[Path], workers: int, progress: Any = None, task_id: Any = None) -> None:
        """Analyse ``files`` and record every result as it lands."""
        nonlocal processed_count
        # The call keeps its old shape without a cache, so anything that stands
        # in for analyze_batch (the resilience tests do) is unaffected by it.
        batch = (
            analyze_batch(files, analyzer, workers, on_event)
            if result_cache is None
            else analyze_batch(files, analyzer, workers, on_event, result_cache=result_cache)
        )
        for path, result in batch:
            done.add(path)
            # A worker's reading issues ride in the result; the parent's
            # tracker is the one the diagnostic report is written from.
            get_tracker().absorb_result(result)
            tracker.add_result(result)
            processed_count += 1
            if progress is not None:
                progress.update(task_id, advance=1)
            # Logged inside the progress block so RichHandler puts it above the bar.
            log_formatted_result(result, processed_count, total_files, advanced)
            if processed_count % analysis_config.SAVE_INTERVAL == 0:
                tracker.save()

    def run(progress: Any = None, task_id: Any = None) -> None:
        """Run the pool, and finish the job by hand if the pool dies.

        A BrokenProcessPool used to reach the user as a bare traceback with every
        remaining file unanalysed. The pool dies for reasons that have nothing to
        do with the audio — most often a worker killed while importing, which on
        Windows is `WinError 1450` — so the right answer is to stop asking for
        workers, not to stop working. What is already recorded stays recorded;
        the rest is finished in this process, slower and reliably.
        """
        workers = max(1, int(analysis_config.MAX_WORKERS))
        try:
            consume(files_to_process, workers, progress, task_id)
        except BrokenProcessPool:
            left = [f for f in files_to_process if f not in done]
            logger.error(
                "The worker pool died after %d of %d files. This is a start-up failure "
                "in the workers, not a problem with your audio — on Windows it is usually "
                "'WinError 1450' while importing. Finishing the remaining %d file(s) in "
                "this process. Use --workers to set a lower number next time.",
                len(done),
                total_files,
                len(left),
            )
            tracker.save()
            consume(left, 1, progress, task_id)

    if _console.HAS_RICH:
        with progress_ctx as progress:
            task_id = progress.add_task("[cyan]Analyzing audio files...", total=total_files)
            run(progress, task_id)
    else:
        run()


def run_analysis_loop(
    all_flac_files: list[Path],
    all_non_flac_files: list[Path],
    output_dir: Path,
    sample_duration: float | None = None,
    deep: bool = False,
    advanced: bool = False,
    on_event: ProgressCallback | None = None,
    repair_in_place: bool = False,
    use_cache: bool = True,
) -> list[dict]:
    """Run the main analysis loop on the provided files.

    Args:
        all_flac_files: List of FLAC files to analyze.
        all_non_flac_files: List of non-FLAC files to report.
        output_dir: Directory for saving progress and reports.
        sample_duration: Override the default audio sample duration (seconds).
            None falls back to `analysis_config.SAMPLE_DURATION`.
        deep: Run Rule 12 (ML) on every file, bypassing the authentic fast path.
            See the ``--deep`` flag.
        advanced: Show numeric scores in the per-file console line (else easy mode).
        on_event: Per-stage progress consumer (``--progress-events``), or None.
        repair_in_place: Replace undecodable files with their lossless repair
            (``--repair-in-place``); off by default.
        use_cache: Answer unchanged files from the result cache and store the
            new verdicts in it (off with ``--no-cache``). Never with
            ``repair_in_place``, which may rewrite the files it reads.

    Returns:
        List of result dictionaries.

    Raises:
        ScanInterrupted: on Ctrl-C during the analysis, once the progress is saved.
    """
    effective_duration = (
        sample_duration if sample_duration is not None else analysis_config.SAMPLE_DURATION
    )
    analyzer = FLACAnalyzer(
        sample_duration=effective_duration, deep=deep, repair_in_place=repair_in_place
    )
    # repair_in_place is not among the options: a file it touches has a reading
    # issue, and such a result is never resumed.
    tracker = ProgressTracker(
        progress_file=output_dir / "progress.json",
        options=options_key(effective_duration, deep),
    )

    # Filter already processed files
    files_to_process = tracker.resume(all_flac_files)

    if not files_to_process:
        logger.info("All files have already been processed!")
        logger.info("Delete progress.json to restart analysis")
    else:
        tracker.set_total(len(all_flac_files))
        processed, total = tracker.get_progress()

        logger.info(f"Resuming: {processed}/{total} files already processed")
        logger.info(f"{len(files_to_process)} files remaining to analyze")
        logger.info(f"Multi-processing: {analysis_config.MAX_WORKERS} workers")
        print()

        result_cache = (
            ResultCache.open_default(effective_duration, deep)
            if use_cache and not repair_in_place
            else None
        )
        try:
            process_flac_files(
                files_to_process, tracker, analyzer, advanced, on_event, result_cache
            )
        except KeyboardInterrupt as exc:
            raise ScanInterrupted(tracker.progress_file if tracker.save() else None) from exc
        except BaseException:
            tracker.save()
            raise
        else:
            tracker.save()
        finally:
            if result_cache is not None:
                if result_cache.hits:
                    logger.info(
                        "Result cache: %d of %d files unchanged since a previous scan "
                        "were answered without being analysed again (--no-cache to "
                        "analyse everything)",
                        result_cache.hits,
                        len(files_to_process),
                    )
                result_cache.close()

    # Add non-FLAC audio files to results
    add_non_flac_results(all_non_flac_files, tracker)

    # Clean up progress file after successful completion
    tracker.cleanup()

    return tracker.get_results()
