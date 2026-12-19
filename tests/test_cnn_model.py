"""Rule 12's network, rebuilt in plain PyTorch, answers as the TorchScript one did.

The reference logits below were produced by the retired TorchScript archive
(``cnn_v4_stereo.ts.pt``, torch 2.14) on four inputs drawn from
``numpy.random.default_rng(0)``; the same draw is repeated here. On torch 2.14
the rebuilt network matched them bit for bit; other torch releases and CPUs
round differently, by less than 1e-3 on logits of this size.
"""

from __future__ import annotations

import hashlib

import numpy as np
import pytest

torch = pytest.importorskip("torch")

from flac_detective.analysis.new_scoring.rules import ml_classifier  # noqa: E402
from flac_detective.analysis.new_scoring.rules.cnn_model import (  # noqa: E402
    TranscodeCNN,
    load_transcode_cnn,
)

_TS_LOGITS = np.array(
    [
        [5.293701648712158, -1.4872676134109497],
        [30.51094627380371, -16.665264129638672],
        [2.9758987426757812, 1.5250043869018555],
        [6.2081451416015625, -2.0580227375030518],
    ],
    dtype=np.float32,
)
_WEIGHTS_SHA256 = "09e5b55a"  # prefix of the bundled file's digest


def _inputs() -> np.ndarray:
    rng = np.random.default_rng(0)
    return rng.uniform(-1, 1, (4, 2, 128, 862)).astype(np.float32)


def test_bundled_weights_are_the_extracted_ones():
    digest = hashlib.sha256(ml_classifier._MODEL_PATH.read_bytes()).hexdigest()
    assert digest.startswith(_WEIGHTS_SHA256)


def test_weights_load_strictly_and_give_the_torchscript_logits():
    model = load_transcode_cnn(str(ml_classifier._MODEL_PATH))
    assert not model.training
    with torch.no_grad():
        logits = model(torch.from_numpy(_inputs())).numpy()
    assert logits.shape == (4, 2)
    np.testing.assert_allclose(logits, _TS_LOGITS, atol=1e-3, rtol=0)
    # The decision itself never moves.
    assert (logits.argmax(1) == _TS_LOGITS.argmax(1)).all()


def test_a_file_with_other_tensors_is_refused(tmp_path):
    state = load_transcode_cnn(str(ml_classifier._MODEL_PATH)).state_dict()
    state.pop("backbone.classifier.1.bias")
    path = tmp_path / "broken.pt"
    torch.save(state, path)
    with pytest.raises(RuntimeError):
        load_transcode_cnn(str(path))


def test_rule12_loads_its_model(monkeypatch):
    monkeypatch.setattr(ml_classifier, "_MODEL", None)
    monkeypatch.setattr(ml_classifier, "_MODEL_LOAD_ATTEMPTED", False)
    model = ml_classifier._load_model()
    assert isinstance(model, TranscodeCNN)
