"""Run with: python -m pytest tests"""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import drones, features, fire
from engine.config import GRID
from engine.plan import rank_zones
from engine.world import World, load_world

CENTRE = np.full(12, 64 * GRID + 64)


def flat(cover=20, slope=0.0):
    h = np.tile(np.arange(GRID)[::-1, None] * slope * 50, (1, GRID)).astype(np.float32)
    return World({}, h, np.full((GRID, GRID), cover, np.uint8), np.zeros((GRID, GRID), np.float32))


def burn(world, speed, minutes=60, toward=90.0):
    a = fire.run(world, CENTRE, np.full(12, speed), np.full(12, toward), minutes,
                 np.random.default_rng(0))
    return a <= minutes


def test_wind_pushes_the_fire_the_right_way():
    lit = burn(flat(), 12.0)
    c = np.nonzero(lit)[2]
    r = np.nonzero(lit)[1]
    assert c.mean() > 68 and abs(r.mean() - 64) < 3      # 90 degrees = east


def test_fire_climbs():
    r = np.nonzero(burn(flat(slope=0.3), 0.0))[1]
    assert r.mean() < 62                                 # north side is higher


def test_water_never_burns():
    w = flat()
    w.cover[:, 70:75] = 80
    assert not burn(w, 15.0, 120)[:, :, 70:].any()


def test_fire_does_not_wrap_around_the_map():
    a = fire.ignite(np.array([64 * GRID + GRID - 1]))
    rate = fire.static_rate(flat())
    wind = fire.wind_factor(np.array([15.0]), np.array([90.0]))
    for m in range(40):
        fire.step(a, m, rate, wind, np.random.default_rng(m))
    assert (a[0, :, :20] == fire.NEVER).all()


def test_drones_share_and_cover():
    a = fire.run(flat(), CENTRE[:1], np.full(1, 8.0), np.full(1, 90.0), 80, np.random.default_rng(1))[0]
    s = drones.Swarm(4, (124, 4), (64, 64), np.random.default_rng(1))
    for m in range(10, 81):
        s.fly(m, a)
    parts = [set(p.tolist()) for p in s.share]
    assert sum(map(len, parts)) == len(set.union(*parts))        # no overlap
    assert max(map(len, parts)) - min(map(len, parts)) <= 1      # equal work
    assert s.coverage(80, a)[0] > 0.9
    assert not (s.fire & (a > 80)).any()                         # never sees fire that is not there


def test_smallest_margin_goes_first():
    w = load_world("gr_evia")
    left = np.array([r.evac_min + 100 for r in w.routes])
    zone2 = [i for i, r in enumerate(w.routes) if r.zone == 2]
    for i in zone2:
        left[i] = w.routes[i].evac_min + 5
    first = rank_zones(w, left)[0]
    assert first["zone"] == 2 and first["margin_min"] == pytest.approx(5, abs=0.2)
    left[zone2[0]] += 20
    assert rank_zones(w, left)[0]["route"] == zone2[0]           # best road of the zone


def test_no_route_alert():
    w = load_world("gr_evia")
    assert all(z["no_route_in_time"] for z in rank_zones(w, np.zeros(len(w.routes))))


def test_routes_go_from_zone_to_map_edge():
    for site in ("ma_immouzzer", "gr_evia", "us_paradise"):
        w = load_world(site)
        for r in w.routes:
            z = w.zones[r.zone]
            assert r.cells[0] == z["row"] * GRID + z["col"]
            row, col = divmod(int(r.cells[-1]), GRID)
            assert row in (0, GRID - 1) or col in (0, GRID - 1)
            rr, cc = np.divmod(r.cells, GRID)
            assert max(np.abs(np.diff(rr)).max(), np.abs(np.diff(cc)).max()) == 1


def test_service_full_run():
    pytest.importorskip("mindspore")
    from engine.service import Simulation
    s = Simulation("gr_evia", 60, 60, 10, 90, 4)
    assert s.state()["priorities"] == []
    s.advance(45)
    st = s.state()
    assert len(st["priorities"]) == len(s.map()["zones"])
    margins = [p["margin_min"] for p in st["priorities"]]
    assert margins == sorted(margins)
    for r in st["routes"]:
        assert 0 <= r["cut_early_min"] <= r["cut_middle_min"] <= r["cut_late_min"] <= 180
    with pytest.raises(ValueError):
        Simulation("gr_evia", 500, 0)
