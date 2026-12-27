"""What the AI knows about one route: only drone sightings, relief, vegetation
and the measured wind. Never the real fire."""
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from .config import CELL_M, GRID
from .fire import edge_minutes
from .world import DST, N, SRC

FAR = 400.0
NAMES = ["fire_time", "fire_time_10pct", "fire_time_fast", "fire_time_left",
         "fire_time_right", "distance_km", "downwind", "wind", "fire_km2",
         "active_share", "sighting_age", "route_km", "route_fuel", "minute", "near_cells"]


def widen(cells):
    """A route is cut when fire reaches it or a cell beside it."""
    r, c = np.divmod(cells, GRID)
    rr = (r[:, None] + np.repeat([-1, 0, 1], 3)).ravel()
    cc = (c[:, None] + np.tile([-1, 0, 1], 3)).ravel()
    ok = (rr >= 0) & (rr < GRID) & (cc >= 0) & (cc < GRID)
    return np.unique(rr[ok] * GRID + cc[ok])


def fire_time(rate, speed, toward, sources):
    """Expected minutes for the fire to reach every cell."""
    g = csr_matrix((edge_minutes(rate, speed, toward), (SRC, DST)), shape=(N, N))
    return np.minimum(dijkstra(g, indices=sources, min_only=True), FAR)


def route_features(world, rate, buffers, swarm, minute, speed, toward):
    """One row per route, or None while no drone has seen the fire."""
    front = np.flatnonzero(swarm.active)
    if not front.size:
        return None
    base = fire_time(rate, speed, toward, front)
    fast = fire_time(rate, speed * 1.3 + 1, toward, front)
    left = fire_time(rate, speed, toward - 25, front)
    right = fire_time(rate, speed, toward + 25, front)
    fr, fc = np.divmod(front, GRID)
    wind = np.array([-np.cos(np.radians(toward)), np.sin(np.radians(toward))])
    age = (minute - swarm.seen.ravel()[front]).mean()
    fuel = world.fuel.ravel()
    rows = []
    for route, cells in zip(world.routes, buffers):
        t = base[cells]
        rr, rc = np.divmod(route.cells, GRID)
        d2 = (rr[:, None] - fr) ** 2 + (rc[:, None] - fc) ** 2
        i, j = np.unravel_index(d2.argmin(), d2.shape)
        dist = np.sqrt(d2[i, j])
        way = np.array([rr[i] - fr[j], rc[i] - fc[j]]) / max(dist, 1e-6)
        rows.append([t.min(), np.quantile(t, 0.1), fast[cells].min(), left[cells].min(),
                     right[cells].min(), dist * CELL_M / 1000, way @ wind, speed,
                     swarm.fire.sum() * CELL_M ** 2 / 1e6, front.size / max(swarm.fire.sum(), 1),
                     age, route.length_km, fuel[cells].mean(), minute,
                     (t < t.min() + 15).sum()])
    return np.array(rows, np.float32)
