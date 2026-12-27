"""Simulate many fires with drones and save (features, real minutes left).

Usage: python scripts/make_dataset.py [fires per site for train] [val] [test]
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import drones, features, fire
from engine.config import FIRST_FLIGHT_MIN, GRID, HORIZON_MIN
from engine.world import load_sites, load_world

LAST_LOOK = 90


def simulate(job):
    site, split, fires, seed = job
    rng = np.random.default_rng(seed)
    world = load_world(site)
    if len(world.zones) < 3:
        return None
    rate = fire.static_rate(world)
    buffers = [features.widen(r.cells) for r in world.routes]
    zone_rc = np.array([(z["row"], z["col"]) for z in world.zones])
    burnable = np.flatnonzero(world.fuel.ravel() > 0.5)
    r, c = np.divmod(burnable, GRID)
    # Start far enough from homes and map edges for a decision to be possible.
    away = np.hypot(r[:, None] - zone_rc[:, 0], c[:, None] - zone_rc[:, 1]).min(1) > 8
    inner = (np.minimum(r, c) > 16) & (np.maximum(r, c) < GRID - 16)
    start = rng.choice(burnable[away & inner], fires)
    speed, toward = rng.uniform(0, 16, fires), rng.uniform(0, 360, fires)
    arrival = fire.run(world, start, speed, toward, LAST_LOOK + HORIZON_MIN, rng, rate=rate)
    rows = []
    for f in range(fires):
        a = arrival[f]
        if (a <= 60).sum() < 15:       # died out by itself
            continue
        n = int(rng.integers(3, 6))
        report = np.clip(np.array(divmod(start[f], GRID)) + rng.integers(-3, 4, 2), 0, GRID - 1)
        swarm = drones.Swarm(n, (GRID - 4, 4), report, rng)
        # The weather station is not perfect.
        v = max(0.0, speed[f] + rng.normal(0, 1.0))
        d = toward[f] + rng.normal(0, 10)
        looks = set(rng.choice(np.arange(20, LAST_LOOK + 1), 3, replace=False).tolist())
        cut = np.array([a.ravel()[b].min() for b in buffers])
        for m in range(FIRST_FLIGHT_MIN, max(looks) + 1):
            swarm.fly(m, a)
            if m not in looks:
                continue
            x = features.route_features(world, rate, buffers, swarm, m, v, d)
            if x is None:
                continue
            for k, route in enumerate(world.routes):
                left = min(max(int(cut[k]) - m, 0), HORIZON_MIN)
                seen = swarm.fire.ravel()[buffers[k]].any()
                rows.append((f, m, k, route.zone, route.evac_min, left, seen, x[k]))
    keys = np.array([r[:7] for r in rows], np.float32)
    return site, split, keys, np.stack([r[7] for r in rows])


if __name__ == "__main__":
    n_train, n_val, n_test = [int(a) for a in sys.argv[1:4]] or [160, 160, 160]
    number = {"train": n_train, "val": n_val, "test": n_test}
    jobs = [(s["id"], s["split"], number[s["split"]], 1000 + i)
            for i, s in enumerate(load_sites())]
    out = {k: [[], [], []] for k in number}
    used = {k: 0 for k in number}
    with ProcessPoolExecutor(4) as pool:
        for i, res in enumerate(pool.map(simulate, jobs)):
            if res is None:
                print(jobs[i][0], "skipped: fewer than 3 inhabited zones")
                continue
            site, split, keys, x = res
            used[split] += 1
            out[split][0].append(np.full(len(keys), i))
            out[split][1].append(keys)
            out[split][2].append(x)
    info = {}
    for split, (s, k, x) in out.items():
        s, k, x = np.concatenate(s), np.concatenate(k), np.concatenate(x)
        # columns of keys: fire, minute, route, zone, evac_min, minutes_left, seen_cut
        np.savez_compressed(ROOT / "data" / f"dataset_{split}.npz", site=s, keys=k, x=x)
        fires = len(np.unique(s * 10000 + k[:, 0]))
        info[split] = {"places": used[split], "fires": fires, "rows": len(k)}
    (ROOT / "results" / "dataset.json").write_text(json.dumps(info, indent=2))
    print(info)
