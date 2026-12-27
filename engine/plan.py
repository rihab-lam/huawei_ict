"""Evacuation order: the zone with the smallest margin goes first."""
import numpy as np

from .config import HORIZON_MIN


def rank_zones(world, minutes_left):
    """margin = minutes before the route is cut - minutes needed to evacuate.

    minutes_left: one value per route. Each zone keeps its route with the
    largest margin. Returns zones sorted from most to least urgent.
    """
    out = []
    for z in world.zones:
        ids = [i for i, r in enumerate(world.routes) if r.zone == z["id"]]
        margins = [float(minutes_left[i]) - world.routes[i].evac_min for i in ids]
        best = int(np.argmax(margins))
        out.append({"zone": z["id"], "route": ids[best], "margin_min": round(margins[best], 1),
                    "beyond_horizon": bool(minutes_left[ids[best]] >= HORIZON_MIN - 1),
                    "no_route_in_time": margins[best] < 0})
    return sorted(out, key=lambda z: z["margin_min"])
