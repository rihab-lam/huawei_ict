"""Fire spread on the grid, adapted from the Alexandridis cellular automaton.

Each minute, a burning cell can light its 8 neighbours. The chance grows with
the vegetation, the wind behind it and the slope up. Turning the published
probability into a rate per minute is our own adaptation.
"""
import numpy as np

from .config import BURN_MIN, C1, C2, CELL_M, GRID, P0, SLOPE_A, STEP_T_MIN
from .world import DIAG, DIRS, DST, SRC, WAY

NEVER = 9999


def wind_factor(speed, toward_deg):
    """Factor for the 8 directions. toward_deg: 0 = north, 90 = east."""
    angle = np.array([np.degrees(np.arctan2(dc, -dr)) for dr, dc in DIRS])
    cos = np.cos(np.radians(angle - np.asarray(toward_deg)[..., None]))
    return np.exp(np.asarray(speed)[..., None] * (C1 + C2 * (cos - 1)))


def static_rate(world):
    """Rate per minute for each direction, indexed by the cell that burns next."""
    h, fuel = world.elevation, world.fuel
    out = np.zeros((8, GRID, GRID), np.float32)
    for k, (dr, dc) in enumerate(DIRS):
        rise = h - np.roll(h, (dr, dc), (0, 1))
        deg = np.clip(np.degrees(np.arctan(rise / (CELL_M * DIAG[k]))), -30, 30)
        out[k] = P0 * fuel * np.exp(SLOPE_A * deg) / (STEP_T_MIN * DIAG[k])
    return out


def _shift(a, dr, dc):
    """Move the maps by one cell without wrapping around the edges."""
    out = np.zeros_like(a)
    r0, r1 = max(dr, 0), GRID + min(dr, 0)
    c0, c1 = max(dc, 0), GRID + min(dc, 0)
    out[:, r0:r1, c0:c1] = a[:, r0 - dr:r1 - dr, c0 - dc:c1 - dc]
    return out


def step(arrival, minute, rate, wind, rng):
    """Advance fires by one minute. arrival has shape (fires, GRID, GRID)."""
    burning = ((arrival <= minute) & (arrival + BURN_MIN > minute)).astype(np.float32)
    hazard = np.zeros_like(burning)
    for k, (dr, dc) in enumerate(DIRS):
        hazard += _shift(burning, dr, dc) * rate[k] * wind[:, k, None, None]
    catches = rng.random(hazard.shape, dtype=np.float32) < 1 - np.exp(-hazard)
    arrival[catches & (arrival == NEVER)] = minute + 1
    return arrival


def drift(speed, toward, rng):
    """Slow random change of the real wind, applied every 10 minutes."""
    speed = np.clip(speed + rng.normal(0, 0.5, np.shape(speed)), 0, 20)
    return speed, toward + rng.normal(0, 5, np.shape(toward))


def ignite(cells):
    arrival = np.full((len(cells), GRID, GRID), NEVER, np.int16)
    arrival[np.arange(len(cells)), cells // GRID, cells % GRID] = 0
    return arrival


def run(world, cells, speed, toward, minutes, rng, start=None, rate=None, t0=0):
    """Simulate several fires together and return the minute each cell burns."""
    rate = static_rate(world) if rate is None else rate
    arrival = ignite(cells) if start is None else start
    for m in range(t0, t0 + minutes):
        if m % 10 == 0:
            speed, toward = drift(speed, toward, rng)
            wind = wind_factor(speed, toward).astype(np.float32)
        elif m == t0:
            wind = wind_factor(speed, toward).astype(np.float32)
        step(arrival, m, rate, wind, rng)
    return arrival


def edge_minutes(rate, speed, toward):
    """Average minutes for the fire to cross each cell-to-cell edge."""
    lam = rate[WAY, DST // GRID, DST % GRID] * wind_factor(speed, toward)[WAY]
    return 1 / np.maximum(lam, 1e-4)
