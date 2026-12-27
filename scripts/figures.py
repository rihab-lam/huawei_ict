"""Pictures for the Word file and the slides, from the saved results."""
import json
import subprocess
import tempfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LightSource

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "figures"
INK, MUTED, GRID_C, BLUE, GREY = "#191919", "#666666", "#e1e0d9", "#257de0", "#a3a29c"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "text.color": INK,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": INK})
COVER = {10: "#8fae7f", 20: "#c0c48c", 30: "#dcd9a6", 40: "#e6dcb8", 50: "#cfc8c2",
         60: "#ddd6cb", 80: "#a9cbe0"}


def base_map(m):
    cover = np.array(m["cover"])
    rgb = np.ones((*cover.shape, 3)) * 0.85
    for k, v in COVER.items():
        rgb[cover == k] = matplotlib.colors.to_rgb(v)
    return LightSource(315, 45).shade_rgb(rgb, np.array(m["elevation_m"], float),
                                          vert_exag=1.2, dx=50, dy=50, blend_mode="soft")


def draw(ax, m, s, base):
    img = base.copy()
    for key, col in (("burnt", (0.23, 0.2, 0.19)), ("burning", (0.93, 0.33, 0.1))):
        if s[key]:
            r, c = np.array(s[key]).T
            img[r, c] = col
    ax.imshow(img, interpolation="nearest")
    chosen = {p["route"] for p in s["priorities"] if not p["no_route_in_time"]}
    for r in m["routes"]:
        y, x = np.array(r["cells"]).T
        ax.plot(x, y, color="white", lw=3.5, solid_capstyle="round")
        on = r["id"] in chosen
        ax.plot(x, y, color=BLUE if on else "#77736c", lw=2.2 if on else 1,
                ls="-" if on else (0, (3, 2)))
    order = {p["zone"]: (i + 1, p) for i, p in enumerate(s["priorities"])}
    for z in m["zones"]:
        text = z["name"]
        if z["id"] in order:
            text = f"{order[z['id']][0]}. {text}"
        ax.plot(z["col"], z["row"], "s", ms=8, color=INK, mec="white", mew=1.5)
        right = z["col"] < 95
        # Go below the point when another zone sits just to the right.
        low = any(0 < o["col"] - z["col"] < 24 and abs(o["row"] - z["row"]) < 10 for o in m["zones"])
        ax.annotate(text, (z["col"], z["row"]), (9 if right else -9, -20 if low else 9),
                    textcoords="offset points", ha="left" if right else "right", fontsize=10,
                    weight="bold", bbox=dict(boxstyle="round,pad=.25", fc="white", ec="none", alpha=.92))
    if s["minute"] >= 10:
        d = np.array(s["drones"])
        ax.plot(d[:, 1], d[:, 0], "o", ms=11, color="white", mec=INK, mew=2)
        ax.plot(d[:, 1], d[:, 0], "+", ms=7, color=INK, mew=1.5)
    ax.set(xticks=[], yticks=[], xlim=(-.5, 127.5), ylim=(127.5, -.5))
    ax.spines[:].set_visible(False)


def panel(ax, m, s):
    ax.axis("off")
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.text(0, .98, f"Minute {s['minute']}", fontsize=20, weight="bold", va="top")
    ax.text(0, .895, f"{m['site']}\nWind {s['wind_ms']:.0f} m/s   Burnt {s['burnt_km2']:.2f} km²\n"
            f"Fire surface seen by drones: {s['fire_surface_seen_pct']:.0f}%",
            va="top", color=MUTED, linespacing=1.5)
    ax.text(0, .69, "Proposed evacuation order", fontsize=13, weight="bold")
    if not s["priorities"]:
        ax.text(0, .62, "Waiting for the first drone sighting", color=MUTED)
    names = {z["id"]: z["name"] for z in m["zones"]}
    evac = {r["id"]: r["evac_min"] for r in m["routes"]}
    for i, p in enumerate(s["priorities"]):
        y = .61 - i * .115
        if p["no_route_in_time"]:
            t = "NO ROAD IN TIME: alert rescuers"
        elif p["beyond_horizon"]:
            t = f"over {p['margin_min']:.0f} min of margin"
        else:
            t = f"{p['margin_min']:.0f} min of margin"
        ax.text(0, y, f"{i + 1}. {names[p['zone']]}", weight="bold", fontsize=12)
        ax.text(0, y - .043, f"{t} (needs {evac[p['route']]:.0f} min to leave)", color=MUTED, fontsize=10)
    ax.text(0, .02, "Simulated fire and drones on real relief.\nRoads are synthetic. Rescuers validate\nevery decision.",
            color=MUTED, fontsize=9, linespacing=1.4)
    for x, y, c, t in ((0, .135, "#ed5419", "burning"), (.3, .135, "#3b3330", "burnt"),
                       (.55, .135, BLUE, "proposed road")):
        ax.plot(x + .015, y, "s", color=c, ms=8)
        ax.text(x + .05, y, t, va="center", fontsize=9, color=MUTED)


def frame(m, s, base, path, dpi=100):
    fig = plt.figure(figsize=(12.8, 7.2), dpi=dpi, facecolor="white")
    draw(fig.add_axes([.02, .03, .53, .94]), m, s, base)
    panel(fig.add_axes([.59, .04, .39, .92]), m, s)
    fig.savefig(path)
    plt.close(fig)


def bars(values, title, path):
    fig, ax = plt.subplots(figsize=(7.5, .62 * len(values) + 1.1), dpi=200)
    names = list(values)[::-1]
    ax.barh(names, [values[n] for n in names], height=.5,
            color=[BLUE if n == "EmberWay" else GREY for n in names])
    for i, n in enumerate(names):
        ax.text(values[n] + 1, i, f"{values[n]:.1f}%", va="center")
    ax.set(xlim=(0, 110), xticks=[])
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0)
    ax.set_title(title, loc="left", fontsize=12, weight="bold", x=0)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    r = json.loads((ROOT / "results" / "metrics.json").read_text())["decisions"]
    bars(r["first_zone_correct_pct"], "First zone to evacuate correctly chosen", OUT / "first_zone.png")
    bars(r["road_open_long_enough_pct"], "Chosen road stayed open long enough", OUT / "road.png")
    d = json.loads((ROOT / "results" / "drones.json").read_text())
    fig, ax = plt.subplots(figsize=(7.5, 3.6), dpi=200)
    for name, col, label in (("sharing", BLUE, "Area shared"), ("no sharing", MUTED, "Not shared")):
        x = [int(n) for n in d[name]]
        y = [v["burning_cells_seen_last_5_min_pct"] for v in d[name].values()]
        ax.plot(x, y, "-o", color=col, lw=2, ms=7)
        ax.text(6.15, y[-1] + (.8 if name == "sharing" else -1), label, va="center")
    ax.set(xlim=(.8, 7.4), ylim=(75, 102), xticks=[1, 2, 3, 4, 6], xlabel="Number of drones")
    ax.set_title("Burning area seen in the last 5 minutes (%)", loc="left", fontsize=12, weight="bold")
    ax.grid(axis="y", color=GRID_C)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(length=0)
    fig.tight_layout()
    fig.savefig(OUT / "drones.png")

    demo = json.loads((ROOT / "demo_data" / "gr_evia.json").read_text())
    m, states = demo["map"], demo["states"]
    base = base_map(m)
    frame(m, states[30], base, OUT / "map_minute_60.png", 150)
    fig = plt.figure(figsize=(6, 6), dpi=200)
    draw(fig.add_axes([0, 0, 1, 1]), m, states[30], base)
    fig.savefig(OUT / "map_only.png")
    plt.close(fig)
    with tempfile.TemporaryDirectory() as t:
        for i, s in enumerate(states):
            frame(m, s, base, f"{t}/{i:03d}.png")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "3", "-i", f"{t}/%03d.png",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "24", str(OUT / "simulation_evia.mp4")],
                       check=True)
