"""Prépare ce que la carte affiche : scénarios enregistrés ou calcul en direct."""
import json
import math
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[1]
if str(RACINE) not in sys.path:
    sys.path.insert(0, str(RACINE))
from engine.config import CELL_M, DRONE_COUNT, GRID
from engine.world import load_sites, load_world

NOMBRE_DRONES = DRONE_COUNT
ENREGISTRES = ("ma_immouzzer", "gr_evia", "us_paradise")


@lru_cache(maxsize=1)
def lieux():
    """Les trois lieux de démonstration d'abord, puis les autres par nom."""
    tous = {s["id"]: s for s in load_sites()}
    reste = sorted((i for i in tous if i not in ENREGISTRES), key=lambda i: tous[i]["name"])
    return {i: tous[i] for i in (*ENREGISTRES, *reste)}


def nom(site_id):
    return {"ma_immouzzer": "Région d'Immouzzer, Maroc", "gr_evia": "Nord de l'Eubée, Grèce",
            "us_paradise": "Région de Paradise, Californie"}.get(site_id, lieux()[site_id]["name"])


def limites(site_id):
    """[[sud, ouest], [nord, est]] : même calcul que scripts/fetch_sites.py."""
    s = lieux()[site_id]
    demi = GRID * CELL_M / 2
    dlat = demi / 111_320
    dlon = demi / (111_320 * math.cos(math.radians(s["lat"])))
    return [[s["lat"] - dlat, s["lon"] - dlon], [s["lat"] + dlat, s["lon"] + dlon]]


def vers_point(site_id, ligne, colonne):
    """Centre d'une case en latitude et longitude. La ligne 0 est au nord."""
    (sud, ouest), (nord, est) = limites(site_id)
    return [nord - (ligne + .5) / GRID * (nord - sud), ouest + (colonne + .5) / GRID * (est - ouest)]


def coordonnees(site_id, position):
    """Position écrite pour l'écran : 30,6815° N, 9,4902° O."""
    lat, lon = vers_point(site_id, *position)
    return (f"{abs(lat):.4f}° {'N' if lat >= 0 else 'S'}, {abs(lon):.4f}° {'E' if lon >= 0 else 'O'}").replace(
        ".", ",")


@lru_cache(maxsize=8)
def drones_en_patrouille(site_id):
    """Positions simulées, sur une case qui peut brûler et à 500 m au moins des zones habitées."""
    monde = load_world(site_id)
    lignes, colonnes = np.mgrid[:GRID, :GRID]
    libre = monde.fuel > 0.5
    libre[:10] = libre[-10:] = libre[:, :10] = libre[:, -10:] = False
    for z in monde.zones:
        libre &= np.hypot(lignes - z["row"], colonnes - z["col"]) >= 10
    positions = []
    for l, c in ((38, 40), (52, 90), (90, 62))[:NOMBRE_DRONES]:
        distance = np.where(libre, np.hypot(lignes - l, colonnes - c), np.inf)
        ligne, colonne = np.unravel_index(distance.argmin(), distance.shape)
        positions.append((int(ligne), int(colonne)))
        libre &= np.hypot(lignes - ligne, colonnes - colonne) >= 10
    return positions


def charger(site_id):
    """Scénario déjà calculé, fourni dans demo_data : 61 états, un toutes les 2 minutes."""
    return json.loads((RACINE / "demo_data" / f"{site_id}.json").read_text(encoding="utf-8"))


def scenario_de_secours(site_id):
    """Le scénario enregistré de la zone s'il existe, sinon le premier."""
    return site_id if site_id in ENREGISTRES else ENREGISTRES[0]


def moteur_disponible():
    """Le calcul en direct a besoin de MindSpore."""
    try:
        import engine.service  # noqa: F401
        return True, ""
    except Exception as e:
        return False, f"{type(e).__name__} : {e}"


def calculer(site_id, ligne, colonne, vent_ms, vers_deg, duree=120, avancement=None):
    """Lance le vrai moteur depuis une case et garde un état par minute."""
    from engine.service import Simulation
    s = Simulation(site_id, ligne, colonne, vent_ms, vers_deg, drone_count=NOMBRE_DRONES, seed=0)
    etats = [s.state()]
    for minute in range(1, duree + 1):
        s.advance(1)
        etats.append(s.state())
        if avancement:
            avancement(minute / duree)
    return {"map": s.map(), "states": etats}
