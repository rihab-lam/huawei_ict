"""Virtual drones that share the whole fire area and keep flying over it."""
import numpy as np
from scipy.ndimage import binary_dilation

from .config import BURN_MIN, CELL_M, DETECT_P, DRONE_SPEED_M_MIN, DRONE_VIEW_M, GRID

VIEW = DRONE_VIEW_M / CELL_M
REACH = DRONE_SPEED_M_MIN / CELL_M      # cells per minute
SUB = 4                                 # positions looked at per minute
SPACING = 5                             # cells between two points to visit
_o = int(np.ceil(VIEW))
_dr, _dc = np.mgrid[-_o:_o + 1, -_o:_o + 1]
_disk = np.hypot(_dr, _dc) <= VIEW
LOOK = np.stack([_dr[_disk], _dc[_disk]], 1)
_g = np.arange(SPACING // 2, GRID, SPACING)
POINTS = np.stack(np.meshgrid(_g, _g, indexing="ij"), -1).reshape(-1, 2)
RING = np.hypot(*np.mgrid[-4:5, -4:5]) <= 4


class Swarm:
    """sharing=True: every drone gets an equal slice of the fire area.
    sharing=False: every drone picks among all points (used as a comparison)."""

    def __init__(self, count, base, report, rng, sharing=True):
        self.rng, self.sharing = rng, sharing
        self.pos = np.repeat(np.array(base, float)[None], count, 0)
        self.report = np.array(report)
        self.seen = np.full((GRID, GRID), -1, np.int16)      # minute of last look
        self.fire = np.zeros((GRID, GRID), bool)             # seen burning or burnt
        self.active = np.zeros((GRID, GRID), bool)           # burning at last look
        self.visited = np.full(len(POINTS), -30.0)
        self.target = [None] * count
        self.share = None

    def _zone(self):
        zone = self.fire.copy()
        zone[tuple(self.report)] = True
        return binary_dilation(zone, RING)

    def _plan(self):
        """Cut the fire area into equal slices around its centre."""
        zone = self._zone()
        todo = np.flatnonzero(zone[POINTS[:, 0], POINTS[:, 1]])
        n = len(self.pos)
        if not self.sharing or len(todo) < n:
            self.share = [todo] * n
            return
        centre = POINTS[todo].mean(0)
        angle = np.arctan2(*(POINTS[todo] - centre).T)
        slices = np.array_split(todo[np.argsort(angle)], n)
        mid = np.array([POINTS[s].mean(0) for s in slices])
        order = np.argsort(np.arctan2(*(self.pos - centre).T))
        best = min(range(n), key=lambda k: np.linalg.norm(
            self.pos[order] - np.roll(mid, k, 0), axis=1).sum())
        self.share = [None] * n
        for i, d in enumerate(order):
            self.share[d] = slices[(i - best) % n]

    def _next(self, d, minute):
        mine = self.share[d]
        p = POINTS[mine]
        waited = minute - self.visited[mine]
        flight = np.linalg.norm(p - self.pos[d], axis=1) / REACH
        inside = self.fire[p[:, 0], p[:, 1]] & ~self.active[p[:, 0], p[:, 1]]
        score = waited * np.where(inside, 0.4, 1.0) - 3 * flight
        return mine[score.argmax()]

    def fly(self, minute, arrival):
        """One minute of flight over the real fire."""
        if self.share is None or minute % 3 == 0:
            self._plan()
        for d in range(len(self.pos)):
            for _ in range(SUB):
                left = REACH / SUB
                if self.target[d] is None:
                    self.target[d] = self._next(d, minute)
                goal = POINTS[self.target[d]]
                gap = goal - self.pos[d]
                dist = np.hypot(*gap)
                self.pos[d] += gap * min(1, left / max(dist, 1e-6))
                if dist <= left:
                    self.visited[self.target[d]] = minute
                    self.target[d] = None
                self._look(d, minute, arrival)

    def _look(self, d, minute, arrival):
        rc = LOOK + np.round(self.pos[d]).astype(int)
        rc = rc[((rc >= 0) & (rc < GRID)).all(1)]
        r, c = rc.T
        a = arrival[r, c]
        lit = a <= minute
        spotted = lit & (self.rng.random(len(r)) < DETECT_P)
        self.seen[r, c] = minute
        self.fire[r, c] |= spotted
        self.active[r, c] = np.where(spotted, a + BURN_MIN > minute, self.active[r, c] & lit)

    def coverage(self, minute, arrival, recent=10):
        """Share of the fire surface already seen on fire, and share of the
        cells burning now that a drone looked at in the last minutes."""
        lit = arrival <= minute
        burning = lit & (arrival + BURN_MIN > minute)
        fresh = burning & (self.seen >= minute - recent) & (self.seen >= 0)
        return ((self.fire & lit).sum() / max(lit.sum(), 1),
                fresh.sum() / max(burning.sum(), 1))
