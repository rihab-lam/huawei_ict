"""One map: relief, vegetation, inhabited zones and evacuation routes."""
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.ndimage import uniform_filter
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from .config import (CELL_M, FUEL, GRID, PEOPLE_PER_BUILT_CELL, PEOPLE_PER_MIN,
                     PREP_MIN, ROAD_KMH)

DATA = Path(__file__).resolve().parents[1] / "data"
# Row grows to the south, column grows to the east.
DIRS = [(-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1)]
N = GRID * GRID


def _edges():
    """Every (from, to) pair of neighbouring cells, grouped by direction."""
    r, c = np.divmod(np.arange(N), GRID)
    src, dst, way = [], [], []
    for k, (dr, dc) in enumerate(DIRS):
        ok = (r + dr >= 0) & (r + dr < GRID) & (c + dc >= 0) & (c + dc < GRID)
        i = np.flatnonzero(ok)
        src.append(i)
        dst.append(i + dr * GRID + dc)
        way.append(np.full(i.size, k))
    return np.concatenate(src), np.concatenate(dst), np.concatenate(way)


SRC, DST, WAY = _edges()
DIAG = np.array([np.hypot(*d) for d in DIRS])


@dataclass
class Route:
    zone: int
    cells: np.ndarray      # flat cell indices, from the zone to the map edge
    length_km: float
    evac_min: float        # minutes to empty the zone by this route


@dataclass
class World:
    site: dict
    elevation: np.ndarray
    cover: np.ndarray
    built: np.ndarray
    zones: list = field(default_factory=list)
    routes: list = field(default_factory=list)

    @property
    def fuel(self):
        f = np.zeros((GRID, GRID), np.float32)
        for cls, (veg, den) in FUEL.items():
            f[self.cover == cls] = (1 + veg) * (1 + den)
        return f


def _inhabited(built, count=4, spacing=16, border=8):
    """Densest built-up clusters, far enough from each other."""
    density = uniform_filter(built, 7, mode="constant")
    density[:border] = density[-border:] = 0
    density[:, :border] = density[:, -border:] = 0
    zones = []
    for _ in range(count):
        r, c = np.unravel_index(density.argmax(), density.shape)
        if density[r, c] < 0.01:
            break
        block = built[max(0, r - 5):r + 6, max(0, c - 5):c + 6]
        people = int(round(block.sum() * PEOPLE_PER_BUILT_CELL, -1)) + 20
        zones.append({"id": len(zones), "name": f"Zone {'ABCD'[len(zones)]}",
                      "row": int(r), "col": int(c), "people": people})
        rr, cc = np.ogrid[:GRID, :GRID]
        density[np.hypot(rr - r, cc - c) < spacing] = 0
    return zones


def _routes(world, per_zone=3):
    """Cheapest ways out of each zone, over the real relief.

    These are NOT real roads: they are plausible tracks. Replace them with
    OpenStreetMap roads before any use on the ground.
    """
    h = world.elevation.ravel()
    slope = np.degrees(np.arctan(np.abs(h[DST] - h[SRC]) / (CELL_M * DIAG[WAY])))
    cost = DIAG[WAY] * (1 + (slope / 8) ** 2)
    cost = np.where(world.cover.ravel()[DST] == 80, cost * 60, cost)
    cost = np.where(world.built.ravel()[DST] > 0.2, cost * 0.7, cost)
    edge = np.arange(GRID)
    sides = [edge, edge * GRID + GRID - 1, (GRID - 1) * GRID + edge, edge * GRID]
    routes = []
    for z in world.zones:
        start = z["row"] * GRID + z["col"]
        penalty, free, first = np.ones(N), list(range(4)), None
        for _ in range(per_zone):
            graph = csr_matrix((cost * penalty[DST], (SRC, DST)), shape=(N, N))
            dist, prev = dijkstra(graph, indices=start, return_predecessors=True)
            side = min(free, key=lambda s: dist[sides[s]].min())
            goal = sides[side][dist[sides[side]].argmin()]
            first = first or dist[goal]
            if dist[goal] > 5 * first and len(routes) and routes[-1].zone == z["id"]:
                break
            path = [goal]
            while path[-1] != start:
                path.append(prev[path[-1]])
            cells = np.array(path[::-1])
            r, c = np.divmod(cells, GRID)
            km = float(np.hypot(np.diff(r), np.diff(c)).sum() * CELL_M / 1000)
            evac = PREP_MIN + km / ROAD_KMH * 60 + z["people"] / PEOPLE_PER_MIN
            routes.append(Route(z["id"], cells, round(km, 2), round(evac, 1)))
            penalty[cells[4:]] = 4
            free.remove(side)
    return routes


def load_sites(split=None):
    sites = json.loads((DATA / "sites.json").read_text())
    return [s for s in sites if split in (None, s["split"])]


def load_world(site_id):
    site = next(s for s in load_sites() if s["id"] == site_id)
    d = np.load(DATA / f"{site_id}.npz")
    w = World(site, d["elevation"], d["cover"], d["built"])
    w.zones = _inhabited(w.built)
    w.routes = _routes(w)
    return w
