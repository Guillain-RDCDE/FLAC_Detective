#!/usr/bin/env python3
"""Extract the tensors of a TorchScript archive into a plain weights file.

Rule 12 shipped its CNN as TorchScript (``cnn_v4_stereo.ts.pt``) up to 2.6.
torch 2.16 removed ``torch.jit.load``, so since 2.7.0 the package bundles the
same tensors as a dictionary (``cnn_v4_stereo.weights.pt``), read with
``torch.load(weights_only=True)`` into the network of
``src/flac_detective/analysis/new_scoring/rules/cnn_model.py``.

Run it with a torch that still has ``torch.jit.load`` (2.14 was used)::

    python ml/export_weights.py cnn_v4_stereo.ts.pt \\
        src/flac_detective/models/cnn_v4_stereo.weights.pt

It then reloads the result into the rebuilt network and checks, on random
inputs, that the logits equal the archive's.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from flac_detective.analysis.new_scoring.rules.cnn_model import load_transcode_cnn  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("archive", help="TorchScript archive (.ts.pt)")
    parser.add_argument("output", help="weights file to write (.weights.pt)")
    args = parser.parse_args()

    scripted = torch.jit.load(args.archive, map_location="cpu")
    scripted.eval()
    state = {name: tensor.clone() for name, tensor in scripted.state_dict().items()}
    torch.save(state, args.output)

    rebuilt = load_transcode_cnn(args.output)
    rng = np.random.default_rng(0)
    probe = torch.from_numpy(rng.uniform(-1, 1, (4, 2, 128, 862)).astype(np.float32))
    with torch.no_grad():
        same = torch.equal(scripted(probe), rebuilt(probe))
    print(f"{len(state)} tensors written to {args.output}; identical logits: {same}")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
