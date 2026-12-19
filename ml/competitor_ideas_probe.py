#!/usr/bin/env python3
"""Read the 2.7.0 instruments on a list of files, through the engine's own modules.

The calibration and stress probe of
``ml/exchange/COMPETITOR_IDEAS_REGISTRATION_2026-12-18.md``. For each file it
records, from the decode the engine itself makes (``AudioCache``):

* ``ac3`` and ``wma``: the AC-3 / E-AC-3 and WMA grid ratios
  (``codec_grids.ac3_ratio`` / ``wma_ratio``);
* ``traj``: the SBR trajectory correlation (``sbr.replication_trajectory``), and
  ``coh``, the 2.1 coherence it sits beside, for reference;
* ``stationary``: the 2.1 stationarity guard both rules abstain under;
* ``near`` and ``step``: the 16-bit lattice reading of 24-bit files
  (``quality.estimate_true_depth``).

Resumable: a path already in the output CSV is skipped. ``--workers`` processes.

    python ml/competitor_ideas_probe.py LIST.txt OUT.csv --label genuine --workers 3
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

FIELDS = [
    "label",
    "path",
    "sr",
    "ch",
    "bits",
    "dur",
    "ac3",
    "ac3_res",
    "wma",
    "wma_res",
    "traj",
    "traj_shift",
    "coh",
    "stationary",
    "depth",
    "near",
    "step",
    "seconds",
    "error",
]


def read_one(path: str, label: str) -> dict:
    """Every reading for one file; ``error`` filled instead of raising."""
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    import numpy as np
    import soundfile as sf

    from flac_detective.analysis.audio_cache import AudioCache
    from flac_detective.analysis.new_scoring.codec_grids import ac3_ratio, wma_ratio
    from flac_detective.analysis.new_scoring.sbr import (
        replication_coherence,
        replication_trajectory,
    )
    from flac_detective.analysis.new_scoring.stationarity import is_stationary
    from flac_detective.analysis.quality import estimate_true_depth

    row: dict = {"label": label, "path": path}
    t0 = time.time()
    cache = None
    try:
        info = sf.info(path)
        row.update(
            sr=info.samplerate,
            ch=info.channels,
            bits=info.subtype,
            dur=round(info.duration, 1),
        )
        cache = AudioCache(Path(path))
        audio, rate = cache.get_full_audio()
        audio = np.asarray(audio, dtype=np.float32)
        mono = audio if audio.ndim == 1 else audio.mean(axis=1)
        row["stationary"] = int(bool(is_stationary(mono, int(rate))))
        row["ac3"], row["ac3_res"] = ac3_ratio(audio, int(rate))
        row["wma"], row["wma_res"] = wma_ratio(audio, int(rate))
        row["traj"], row["traj_shift"] = replication_trajectory(mono, int(rate))
        row["coh"] = replication_coherence(mono, int(rate))[0]
        if info.subtype in ("PCM_24", "PCM_32", "FLOAT", "DOUBLE"):
            depth = estimate_true_depth(Path(path))
            row["depth"] = depth["estimated_depth"]
            row["near"] = depth.get("near_grid_share", float("nan"))
            row["step"] = depth.get("lattice_step", float("nan"))
    except Exception as exc:  # noqa: BLE001 - a probe records, it does not stop
        row["error"] = f"{type(exc).__name__}: {exc}"[:300]
    finally:
        if cache is not None:
            cache.clear()
    for key, value in list(row.items()):
        if isinstance(value, float):
            row[key] = f"{value:.5g}"
    row["seconds"] = round(time.time() - t0, 2)
    return row


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("list", help="text file, one path per line")
    parser.add_argument("out", help="CSV to append to")
    parser.add_argument("--label", required=True)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()

    paths = [
        line.strip().lstrip("﻿")
        for line in Path(args.list).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    out = Path(args.out)
    done = set()
    if out.exists():
        with out.open(encoding="utf-8", newline="") as f:
            done = {r["path"] for r in csv.DictReader(f) if not r.get("error")}
    todo = [p for p in paths if p not in done and os.path.exists(p)]
    print(f"{len(paths)} listed, {len(done)} done, {len(todo)} to read", flush=True)
    new = not out.exists()
    with out.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        if new:
            writer.writeheader()
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = [pool.submit(read_one, p, args.label) for p in todo]
            for n, future in enumerate(as_completed(futures), 1):
                writer.writerow(future.result())
                f.flush()
                if n % 25 == 0:
                    print(f"{n}/{len(todo)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
