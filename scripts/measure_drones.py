"""Fire surface covered by 1 to 6 drones, with and without sharing the area."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import drones, fire
from engine.config import GRID
from engine.world import load_sites, load_world

FIRES, COUNTS = 16, (1, 2, 3, 4, 6)


def measure(job):
    i, site = job
    rng = np.random.default_rng(500 + i)
    w = load_world(site)
    middle = np.arange(N0 := 40, GRID - N0)
    cells = np.array([r * GRID + c for r in middle for c in middle if w.fuel[r, c] > 0.5])
    a = fire.run(w, rng.choice(cells, FIRES), rng.uniform(0, 16, FIRES),
                 rng.uniform(0, 360, FIRES), 90, rng)
    out = []
    for f in range(FIRES):
        if (a[f] <= 60).sum() < 15:
            continue
        r, c = np.unravel_index(a[f].argmin(), a[f].shape)
        for sharing in (True, False):
            for n in COUNTS:
                swarm = drones.Swarm(n, (GRID - 4, 4), (r, c), rng, sharing)
                seen = []
                for m in range(10, 91):
                    swarm.fly(m, a[f])
                    if m >= 30:
                        seen.append(swarm.coverage(m, a[f]) + swarm.coverage(m, a[f], 5)[1:])
                out.append((sharing, n, *np.mean(seen, 0)))
    return out


if __name__ == "__main__":
    sites = [s["id"] for s in load_sites("test")]
    with ProcessPoolExecutor(4) as pool:
        rows = np.array([r for part in pool.map(measure, enumerate(sites)) for r in part])
    res = {"fires": int(((rows[:, 0] == 1) & (rows[:, 1] == 1)).sum()), "from_minute": 30, "to_minute": 90}
    for sharing, name in ((1, "sharing"), (0, "no sharing")):
        res[name] = {}
        for n in COUNTS:
            m = rows[(rows[:, 0] == sharing) & (rows[:, 1] == n)][:, 2:].mean(0) * 100
            res[name][n] = {"fire_surface_seen_pct": round(m[0], 1),
                            "burning_cells_seen_last_10_min_pct": round(m[1], 1),
                            "burning_cells_seen_last_5_min_pct": round(m[2], 1)}
    (ROOT / "results" / "drones.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))
