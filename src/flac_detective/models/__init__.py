"""Bundled ML model weights for Rule 12 (CNN transcode classifier).

`cnn_v4_stereo.weights.pt` is a plain dictionary of tensors, read with
`torch.load(weights_only=True)` into the network defined in
`analysis/new_scoring/rules/cnn_model.py`. It holds the weights of the
TorchScript archive shipped up to 2.6 (`cnn_v4_stereo.ts.pt`), extracted by
`ml/export_weights.py`; torch 2.16 can no longer read TorchScript.
"""
