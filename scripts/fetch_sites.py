"""Download real relief and land cover for each site and save one .npz per site.

Sources (public, no account needed):
- ESA WorldCover 2021 v200, 10 m land cover, CC BY 4.0
- Copernicus DEM GLO-30, 30 m elevation
"""
import json
import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.windows import from_bounds

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine.config import CELL_M, GRID


def corner(lat, lon, step):
    la, lo = math.floor(lat / step) * step, math.floor(lon / step) * step
    ns, ew = ("N" if la >= 0 else "S"), ("E" if lo >= 0 else "W")
    return f"{ns}{abs(la):02d}", f"{ew}{abs(lo):03d}"


def read(url, box, resampling, size):
    with rasterio.open(url) as d:
        w = from_bounds(*box, d.transform)
        return d.read(1, window=w, out_shape=(size, size), resampling=resampling)


def per_cell(cover10):
    """10 m classes -> main class and built-up share of each 50 m cell."""
    k = cover10.shape[0] // GRID
    blocks = cover10.reshape(GRID, k, GRID, k).swapaxes(1, 2).reshape(GRID, GRID, k * k)
    classes = np.unique(cover10)
    counts = np.stack([(blocks == c).sum(-1) for c in classes])
    return classes[counts.argmax(0)].astype(np.uint8), (blocks == 50).mean(-1).astype(np.float32)


def fetch(site):
    lat, lon = site["lat"], site["lon"]
    half = GRID * CELL_M / 2
    dlat = half / 111_320
    dlon = half / (111_320 * math.cos(math.radians(lat)))
    box = (lon - dlon, lat - dlat, lon + dlon, lat + dlat)
    a, b = corner(lat, lon, 3)
    cover_url = ("https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/"
                 f"ESA_WorldCover_10m_2021_v200_{a}{b}_Map.tif")
    a, b = corner(lat, lon, 1)
    name = f"Copernicus_DSM_COG_10_{a}_00_{b}_00_DEM"
    dem_url = f"https://copernicus-dem-30m.s3.eu-central-1.amazonaws.com/{name}/{name}.tif"
    # A box that crosses a tile border would be cropped, so refuse it.
    if (math.floor(box[0]) != math.floor(box[2])
            or math.floor(box[1]) != math.floor(box[3])):
        return site["id"], "crosses a tile border: move the centre"
    cover, built = per_cell(read(cover_url, box, Resampling.nearest, GRID * 5))
    dem = read(dem_url, box, Resampling.average, GRID).astype(np.float32)
    np.savez_compressed(ROOT / "data" / f"{site['id']}.npz", cover=cover, built=built, elevation=dem)
    classes, n = np.unique(cover, return_counts=True)
    share = {int(c): round(float(k) / cover.size, 2) for c, k in zip(classes, n)}
    return site["id"], f"relief {dem.min():.0f}-{dem.max():.0f} m, cover {share}"


if __name__ == "__main__":
    sites = json.loads((ROOT / "data" / "sites.json").read_text())
    with ThreadPoolExecutor(8) as pool:
        for sid, msg in pool.map(fetch, sites):
            print(f"{sid:22s} {msg}")
