"""How much of the error is pure chance? Restart the same real fire, with the
real wind, many times: the spread between runs cannot be predicted by anyone."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import features, fire
from engine.config import GRID, HORIZON_MIN
from engine.world import load_sites, load_world

FIRES, RUNS = 14, 16


def one(job):
    i, site = job
    rng = np.random.default_rng(900 + i)
    w = load_world(site)
    rate = fire.static_rate(w)
    buffers = [features.widen(r.cells) for r in w.routes]
    ok = [r * GRID + c for r in range(20, 108) for c in range(20, 108) if w.fuel[r, c] > 0.5]
    gaps = []
    for _ in range(FIRES):
        v, d, m = rng.uniform(0, 16), rng.uniform(0, 360), int(rng.integers(20, 91))
        a = fire.run(w, rng.choice(ok, 1), np.array([v]), np.array([d]), m, rng, rate=rate)
        a[a > m] = fire.NEVER
        b = fire.run(w, None, np.full(RUNS, v), np.full(RUNS, d), HORIZON_MIN, rng,
                     start=np.repeat(a, RUNS, 0), rate=rate, t0=m)
        for cells in buffers:
            left = np.clip(b.reshape(RUNS, -1)[:, cells].min(1).astype(int) - m, 0, HORIZON_MIN)
            mid = np.array([np.median(np.delete(left, j)) for j in range(RUNS)])
            use = (left > 0) & (left < HORIZON_MIN)
            gaps += np.abs(left - mid)[use].tolist()
    return gaps


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        gaps = sum(pool.map(one, enumerate(s["id"] for s in load_sites("test"))), [])
    res = {"error_with_perfect_information_min": round(float(np.mean(gaps)), 1), "values": len(gaps)}
    (ROOT / "results" / "chance_floor.json").write_text(json.dumps(res))
    print(res)
