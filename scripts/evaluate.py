"""Measure the model on fires in places it never saw during training."""
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine.config import HORIZON_MIN as H
from engine.model import CutTimeModel


def answer(model, k, x):
    p = model.predict(x)
    p[k[:, 6] > 0] = 0        # drones already saw fire on this road
    return p


def load(split):
    d = np.load(ROOT / "data" / f"dataset_{split}.npz")
    return d["site"], d["keys"], d["x"]


def situations(site, keys):
    """Rows of the same place, fire and minute."""
    code = site * 1e6 + keys[:, 0] * 1e3 + keys[:, 1]
    order = np.argsort(code, kind="stable")
    return np.split(order, np.flatnonzero(np.diff(code[order])) + 1)


def decisions(site, keys, x, guesses):
    """Compare each way of choosing with what the fire really did.

    guesses: minutes left for each route, one array per method. Every method,
    simple ones included, knows the roads that drones already saw on fire.
    Zones whose roads are all cut already are left out: nothing to decide.
    """
    methods = list(guesses) + ["closest fire", "longest evacuation"]
    first = dict.fromkeys(methods, 0)
    road = dict.fromkeys(list(guesses) + ["shortest open road"], 0)
    n_first = n_road = 0
    for rows in situations(site, keys):
        k = keys[rows]
        real, evac, zone, seen = k[:, 5], k[:, 4], k[:, 3], k[:, 6] > 0
        zones = [z for z in np.unique(zone)
                 if (real[zone == z] > 0).any() and (~seen[zone == z]).any()]
        if not zones:
            continue
        best = lambda left: np.array([(left - evac)[zone == z].max() for z in zones])
        truth = best(real)
        # Only count cases where the fire really cuts every road of that zone.
        if len(zones) > 1 and real[zone == zones[truth.argmin()]].max() < H:
            n_first += 1
            ok = lambda i: truth[i] <= truth.min() + 1e-6
            for name, g in guesses.items():
                first[name] += ok(best(g[rows]).argmin())
            near = np.array([x[rows, 5][zone == z].min() for z in zones])
            first["closest fire"] += ok(near.argmin())
            slow = np.array([evac[zone == z].min() for z in zones])
            first["longest evacuation"] += ok(slow.argmax())
        for z in zones:
            m = np.flatnonzero((zone == z) & ~seen)
            works = real[m] >= evac[m]
            if works.any() and not works.all():
                n_road += 1
                for name, g in guesses.items():
                    road[name] += works[(g[rows][m] - evac[m]).argmax()]
                road["shortest open road"] += works[evac[m].argmin()]
    pct = lambda d, n: {a: round(100 * float(b) / max(n, 1), 1) for a, b in d.items()}
    return {"first_zone_correct_pct": pct(first, n_first), "first_zone_cases": n_first,
            "road_open_long_enough_pct": pct(road, n_road), "road_cases": n_road}


if __name__ == "__main__":
    model = CutTimeModel()
    # Which answer to use for decisions is chosen on the validation places.
    s, k, x = load("val")
    p = answer(model, k, x)
    val = {q: decisions(s, k, x, {"EmberWay": p[:, i]}) for i, q in enumerate(["early", "middle"])}
    use = max(val, key=lambda q: val[q]["first_zone_correct_pct"]["EmberWay"]
              + val[q]["road_open_long_enough_pct"]["EmberWay"])

    # Simple rules get one multiplier, fitted on the training places.
    _, kt, xt = load("train")
    cut = (kt[:, 5] > 0) & (kt[:, 5] < H)
    factor = {c: float(np.median(kt[cut, 5] / np.maximum(xt[cut, c], 0.05))) for c in (0, 5)}

    s, k, x = load("test")
    t0 = time.perf_counter()
    p = answer(model, k, x)
    ms_row = (time.perf_counter() - t0) * 1000 / len(x)
    y = k[:, 5]
    cut = (y > 0) & (y < H)
    open_ = y > 0
    col = 0 if use == "early" else 1
    formula = np.where(k[:, 6] > 0, 0, np.clip(x[:, 0] * factor[0], 0, H))
    ways = {"EmberWay": p[:, col], "relief + wind formula": formula}
    mae = lambda g: round(float(np.abs(np.clip(g, 0, H)[cut] - y[cut]).mean()), 1)
    soon, said = y[open_] <= 60, p[open_, 0] <= 60
    result = {
        "test_places": len(np.unique(s)), "test_rows_open_routes": int(open_.sum()),
        "routes_really_cut": int(cut.sum()),
        "error_min": {"EmberWay": mae(p[:, 1]), "relief + wind formula": mae(x[:, 0] * factor[0]),
                      "distance only": mae(x[:, 5] * factor[5])},
        "real_time_later_than_early_answer_pct": round(100 * float((y[open_] >= p[open_, 0]).mean()), 1),
        "cut_within_60_min": {"cases": int(soon.sum()),
                              "warned_pct": round(100 * float(said[soon].mean()), 1),
                              "warnings_correct_pct": round(100 * float(soon[said].mean()), 1)},
        "validation": val, "answer_used_for_decisions": use, "decisions": decisions(s, k, x, ways),
        "decisions_by_place": {}, "ms_per_route": round(ms_row, 4),
    }
    from engine.world import load_sites
    names = [q["name"] for q in load_sites()]
    for i in np.unique(s):
        m = s == i
        result["decisions_by_place"][names[int(i)]] = decisions(
            s[m], k[m], x[m], {a: g[m] for a, g in ways.items()})
    np.savez_compressed(ROOT / "results" / "test_predictions.npz", real=y, pred=p)
    (ROOT / "results" / "metrics.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
