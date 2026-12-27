"""Train the network. Keeps the version that is best on the validation places."""
import json
import sys
import time
from pathlib import Path

import mindspore as ms
import numpy as np
from mindspore import Tensor, nn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine.config import HORIZON_MIN
from engine.model import FOLDER, CutTimeNet, PinballLoss, scale

EPOCHS, BATCH, RATE = 40, 512, 2e-3


def load(split):
    d = np.load(ROOT / "data" / f"dataset_{split}.npz")
    open_ = d["keys"][:, 5] > 0        # a route already cut needs no forecast
    return scale(d["x"][open_]), d["keys"][open_, 5:6] / HORIZON_MIN


if __name__ == "__main__":
    ms.set_seed(0)
    rng = np.random.default_rng(0)
    x, y = load("train")
    xv, yv = load("val")
    mean, std = x.mean(0), x.std(0) + 1e-6
    x, xv = [((a - mean) / std).astype(np.float32) for a in (x, xv)]
    y, yv = y.astype(np.float32), yv.astype(np.float32)

    net, loss_fn = CutTimeNet(), PinballLoss()
    steps = EPOCHS * (len(x) // BATCH)
    schedule = nn.cosine_decay_lr(1e-5, RATE, steps, len(x) // BATCH, EPOCHS)
    optimizer = nn.Adam(net.trainable_params(), learning_rate=schedule)
    grad = ms.value_and_grad(lambda a, b: loss_fn(net(a), b), None, optimizer.parameters)

    FOLDER.mkdir(parents=True, exist_ok=True)
    best, log, t0 = 9.0, [], time.time()
    for epoch in range(EPOCHS):
        order, total = rng.permutation(len(x)), 0.0
        for i in range(len(x) // BATCH):
            b = order[i * BATCH:(i + 1) * BATCH]
            loss, g = grad(Tensor(x[b]), Tensor(y[b]))
            optimizer(g)
            total += float(loss)
        val = float(loss_fn(net(Tensor(xv)), Tensor(yv)))
        log.append([total / (len(x) // BATCH), val])
        if val < best:
            best = val
            ms.save_checkpoint(net, str(FOLDER / "cut_time.ckpt"))
        if epoch % 5 == 4:
            print(f"epoch {epoch + 1}: train {log[-1][0]:.4f}, validation {val:.4f}")
    (FOLDER / "scaling.json").write_text(json.dumps(
        {"mean": mean.tolist(), "std": std.tolist(), "log": log,
         "train_rows": len(x), "seconds": round(time.time() - t0, 1)}))
    print(f"best validation {best:.4f}, {time.time() - t0:.0f} s")
