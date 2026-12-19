"""Rule 12's network, written out in plain PyTorch so any torch can load it.

The model shipped as a TorchScript archive (``cnn_v4_stereo.ts.pt``) read by
``torch.jit.load``. TorchScript is being retired: torch 2.16 no longer has
``torch.jit.load`` at all, and earlier releases already warn that it "is not
supported in Python 3.14+ and may break". On a current install the load failed,
the failure was logged at WARNING and swallowed, and Rule 12 contributed nothing
— silently, on every file, for anyone who had installed the ``[ml]`` extra.

So the network is described here and its weights travel as a plain tensor
dictionary (``cnn_v4_stereo.weights.pt``), read with
``torch.load(weights_only=True)``, which every torch since 2.0 supports and
which runs no code from the file. The weights are the ones the TorchScript
archive held, extracted from it unchanged (360 tensors, 4,051,887 parameters).

The architecture is EfficientNet-B0 as torchvision builds it — the network the
model was trained as (``ml/train.py``, ``TranscodeCNN``) — with the two changes
training made: a stem taking 2 channels (mid and side mel spectrograms) and a
2-class head. The module names are torchvision's, so the weight dictionary
loads with ``strict=True``: a missing or unexpected tensor is an error, never a
silently random layer. torchvision itself is not needed, and not imported.

Equivalence was measured, not assumed: on the same inputs this module and the
TorchScript archive (torch 2.14, where it still loads) give the same logits —
see ``tests/test_cnn_model.py`` and the 2.7.0 entry of the CHANGELOG.

This module imports torch at the top: it is imported only once Rule 12 has
found torch installed (``ml_classifier._load_model``).
"""

from __future__ import annotations

import torch
from torch import nn

# (expand ratio, kernel, stride, input channels, output channels, repeats):
# EfficientNet-B0, width and depth multipliers 1.0.
_B0_STAGES = (
    (1, 3, 1, 32, 16, 1),
    (6, 3, 2, 16, 24, 2),
    (6, 5, 2, 24, 40, 2),
    (6, 3, 2, 40, 80, 3),
    (6, 5, 1, 80, 112, 3),
    (6, 5, 2, 112, 192, 4),
    (6, 3, 1, 192, 320, 1),
)
_STEM_CHANNELS = 32
_HEAD_CHANNELS = 1280
_BN_EPS = 1e-5  # torchvision's EfficientNet (v1) BatchNorm, read in the archive


def _conv_bn(c_in: int, c_out: int, kernel: int, stride: int, groups: int, act: bool):
    """Convolution, batch norm and (optionally) SiLU: torchvision's Conv2dNormActivation."""
    layers: list[nn.Module] = [
        nn.Conv2d(c_in, c_out, kernel, stride, (kernel - 1) // 2, groups=groups, bias=False),
        nn.BatchNorm2d(c_out, eps=_BN_EPS),
    ]
    if act:
        layers.append(nn.SiLU(inplace=True))
    return nn.Sequential(*layers)


class SqueezeExcitation(nn.Module):
    """Channel attention: global pool, two 1x1 convolutions, sigmoid scale."""

    def __init__(self, channels: int, squeeze: int):
        super().__init__()
        self.avgpool = nn.AdaptiveAvgPool2d(1)
        self.fc1 = nn.Conv2d(channels, squeeze, 1)
        self.fc2 = nn.Conv2d(squeeze, channels, 1)
        self.activation = nn.SiLU()
        self.scale_activation = nn.Sigmoid()

    def forward(self, x):
        scale = self.fc2(self.activation(self.fc1(self.avgpool(x))))
        return self.scale_activation(scale) * x


class MBConv(nn.Module):
    """Inverted residual block: expand, depthwise, squeeze-excite, project."""

    def __init__(self, expand: int, kernel: int, stride: int, c_in: int, c_out: int):
        super().__init__()
        hidden = c_in * expand
        layers: list[nn.Module] = []
        if expand != 1:
            layers.append(_conv_bn(c_in, hidden, 1, 1, 1, act=True))
        layers.append(_conv_bn(hidden, hidden, kernel, stride, hidden, act=True))
        layers.append(SqueezeExcitation(hidden, max(1, c_in // 4)))
        layers.append(_conv_bn(hidden, c_out, 1, 1, 1, act=False))
        self.block = nn.Sequential(*layers)
        self.use_residual = stride == 1 and c_in == c_out

    def forward(self, x):
        out = self.block(x)
        # Stochastic depth is the identity in evaluation, which is all this
        # module is ever used for.
        return out + x if self.use_residual else out


class Backbone(nn.Module):
    """EfficientNet-B0 with a stem of ``in_channels`` and a ``num_classes`` head."""

    def __init__(self, in_channels: int, num_classes: int):
        super().__init__()
        stages: list[nn.Module] = [_conv_bn(in_channels, _STEM_CHANNELS, 3, 2, 1, act=True)]
        for expand, kernel, stride, c_in, c_out, repeats in _B0_STAGES:
            blocks = [
                MBConv(expand, kernel, stride if i == 0 else 1, c_in if i == 0 else c_out, c_out)
                for i in range(repeats)
            ]
            stages.append(nn.Sequential(*blocks))
        stages.append(_conv_bn(_B0_STAGES[-1][4], _HEAD_CHANNELS, 1, 1, 1, act=True))
        self.features = nn.Sequential(*stages)
        self.avgpool = nn.AdaptiveAvgPool2d(1)
        self.classifier = nn.Sequential(
            nn.Dropout(p=0.2, inplace=True), nn.Linear(_HEAD_CHANNELS, num_classes)
        )

    def forward(self, x):
        return self.classifier(torch.flatten(self.avgpool(self.features(x)), 1))


class TranscodeCNN(nn.Module):
    """The trained model's top level (its weights are named ``backbone.*``)."""

    def __init__(self, in_channels: int = 2, num_classes: int = 2):
        super().__init__()
        self.backbone = Backbone(in_channels, num_classes)

    def forward(self, x):
        return self.backbone(x)


def load_transcode_cnn(weights_path: str) -> TranscodeCNN:
    """The trained network in evaluation mode, from a plain tensor dictionary.

    Raises:
        Whatever ``torch.load`` or ``load_state_dict(strict=True)`` raises: a
        file that does not hold exactly this network's tensors is refused.
    """
    state = torch.load(weights_path, map_location="cpu", weights_only=True)
    stem = state["backbone.features.0.0.weight"]
    model = TranscodeCNN(in_channels=int(stem.shape[1]))
    model.load_state_dict(state, strict=True)
    model.eval()
    return model
