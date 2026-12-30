"""Save a recorded fire for the three demo maps, so the app can be drawn
without running Python. One JSON per map: {"map": ..., "states": [...]}"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine.config import DRONE_COUNT
from engine.service import Simulation

# site, start row, start column, wind in m/s, direction the wind blows to
DEMOS = [("ma_immouzzer", 66, 40, 10, 80), ("gr_evia", 70, 50, 10, 60),
         ("us_paradise", 40, 70, 9, 225)]

if __name__ == "__main__":
    folder = ROOT / "demo_data"
    folder.mkdir(exist_ok=True)
    for site, row, col, speed, toward in DEMOS:
        s = Simulation(site, row, col, speed, toward, drone_count=DRONE_COUNT, seed=3)
        states = [s.state()]
        for _ in range(60):
            s.advance(2)
            states.append(s.state())
        path = folder / f"{site}.json"
        path.write_text(json.dumps({"map": s.map(), "states": states}, separators=(",", ":")))
        last = states[30]
        print(site, f"{path.stat().st_size / 1e6:.1f} MB", "minute", last["minute"],
              last["burnt_km2"], "km2", last["fire_surface_seen_pct"], "% seen")
        for p in last["priorities"]:
            print("   ", s.world.zones[p["zone"]]["name"], p)
