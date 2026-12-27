"""The only file the app needs: start a fire, advance it, read the state."""
import numpy as np

from . import drones, features, fire
from .config import BURN_MIN, CELL_M, FIRST_FLIGHT_MIN, GRID
from .model import CutTimeModel
from .plan import rank_zones
from .world import load_world

MODEL = None


class Simulation:
    def __init__(self, site, row, col, wind_ms=8.0, wind_toward_deg=90.0, drone_count=4, seed=0):
        global MODEL
        MODEL = MODEL or CutTimeModel()
        self.rng = np.random.default_rng(seed)
        self.world = load_world(site)
        if not (0 <= row < GRID and 0 <= col < GRID):
            raise ValueError("The fire must start inside the map")
        if self.world.fuel[row, col] == 0:
            raise ValueError("Nothing can burn here (water, snow or bare soil)")
        self.rate = fire.static_rate(self.world)
        self.buffers = [features.widen(r.cells) for r in self.world.routes]
        self.arrival = fire.ignite(np.array([row * GRID + col]))
        self.set_wind(wind_ms, wind_toward_deg)
        self.swarm = drones.Swarm(drone_count, (GRID - 4, 4), (row, col), self.rng)
        self.minute = 0

    def set_wind(self, wind_ms, wind_toward_deg):
        """Direction = where the wind blows TO. 0 is north, 90 is east."""
        self.wind = (float(np.clip(wind_ms, 0, 20)), float(wind_toward_deg) % 360)

    def advance(self, minutes=1):
        for _ in range(minutes):
            w = fire.wind_factor(np.array([self.wind[0]]), np.array([self.wind[1]]))
            fire.step(self.arrival, self.minute, self.rate, w.astype(np.float32), self.rng)
            self.minute += 1
            if self.minute >= FIRST_FLIGHT_MIN:
                self.swarm.fly(self.minute, self.arrival[0])

    def map(self):
        """Fixed data, to draw once."""
        w = self.world
        return {"site": w.site["name"], "grid": GRID, "cell_m": CELL_M,
                "elevation_m": np.round(w.elevation).astype(int).tolist(),
                "cover": w.cover.tolist(), "zones": w.zones,
                "routes": [{"id": i, "zone": r.zone, "length_km": r.length_km,
                            "evac_min": r.evac_min,
                            "cells": [[int(c) // GRID, int(c) % GRID] for c in r.cells]}
                           for i, r in enumerate(w.routes)]}

    def state(self):
        """Everything that changes each minute."""
        a, m = self.arrival[0], self.minute
        lit = a <= m
        burning = lit & (a + BURN_MIN > m)
        seen, recent = self.swarm.coverage(m, a)
        out = {"minute": m, "wind_ms": self.wind[0], "wind_toward_deg": self.wind[1],
               "burning": np.argwhere(burning).tolist(),
               "burnt": np.argwhere(lit & ~burning).tolist(),
               "burnt_km2": round(float(lit.sum() * CELL_M ** 2 / 1e6), 2),
               "drones": [[round(float(r), 1), round(float(c), 1)] for r, c in self.swarm.pos],
               "fire_surface_seen_pct": round(100 * float(seen), 1),
               "burning_seen_last_10_min_pct": round(100 * float(recent), 1),
               "routes": [], "priorities": []}
        x = features.route_features(self.world, self.rate, self.buffers, self.swarm, m, *self.wind)
        if x is None:
            return out
        p = MODEL.predict(x)
        # A route already seen on fire is cut, whatever the model says.
        for i, cells in enumerate(self.buffers):
            if self.swarm.fire.ravel()[cells].any():
                p[i] = 0
        out["routes"] = [{"id": i, "cut_early_min": round(float(q[0])),
                          "cut_middle_min": round(float(q[1])),
                          "cut_late_min": round(float(q[2]))} for i, q in enumerate(p)]
        out["priorities"] = rank_zones(self.world, p[:, DECISION])
        return out


DECISION = 0    # 0 = early answer (careful), 1 = middle answer
