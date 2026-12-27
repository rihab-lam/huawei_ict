"""Small MindSpore network: minutes before the fire cuts a route.

It answers with three numbers: early (10%), middle (50%) and late (90%).
"""
import json
from pathlib import Path

import mindspore as ms
import numpy as np
from mindspore import Tensor, nn, ops

from .config import HORIZON_MIN
from .features import NAMES

FOLDER = Path(__file__).resolve().parents[1] / "results" / "model"
QUANTILES = (0.1, 0.5, 0.9)


class CutTimeNet(nn.Cell):
    def __init__(self, inputs=len(NAMES), width=64):
        super().__init__()
        self.body = nn.SequentialCell(
            nn.Dense(inputs, width), nn.ReLU(),
            nn.Dense(width, width), nn.ReLU(),
            nn.Dense(width, 3))

    def construct(self, x):
        out = self.body(x)
        early = out[:, 0:1]
        # Each next answer adds a positive step, so early <= middle <= late.
        middle = early + ops.softplus(out[:, 1:2])
        late = middle + ops.softplus(out[:, 2:3])
        return ops.concat((early, middle, late), axis=1)


class PinballLoss(nn.Cell):
    """Loss that teaches a network to give quantiles instead of one average."""

    def __init__(self):
        super().__init__()
        self.q = Tensor(np.array([QUANTILES], np.float32))

    def construct(self, pred, target):
        # Beyond the horizon we only know "later", so answers are capped too.
        gap = target - ops.minimum(pred, Tensor(1.05, ms.float32))
        return ops.maximum(self.q * gap, (self.q - 1) * gap).mean()


def scale(x):
    """Logarithm for sizes and times; 'downwind' (column 6) is already -1..1."""
    out = np.log1p(np.maximum(x, 0))
    out[:, 6] = x[:, 6]
    return out


class CutTimeModel:
    def __init__(self, folder=FOLDER):
        info = json.loads((Path(folder) / "scaling.json").read_text())
        self.mean = np.array(info["mean"], np.float32)
        self.std = np.array(info["std"], np.float32)
        self.net = CutTimeNet()
        ms.load_checkpoint(str(Path(folder) / "cut_time.ckpt"), self.net)
        self.net.set_train(False)

    def predict(self, x):
        z = ((scale(x) - self.mean) / self.std).astype(np.float32)
        out = self.net(Tensor(z)).asnumpy() * HORIZON_MIN
        return np.clip(out, 0, HORIZON_MIN)
