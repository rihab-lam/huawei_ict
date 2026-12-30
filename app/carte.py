"""Dessine la carte réelle et ce que la simulation ajoute dessus."""
import folium
import numpy as np

from scenarios import limites, vers_point

ROUGE, BRUN, BLEU, GRIS, ENCRE = "#dc321e", "#3b3330", "#2f8cff", "#d5dad7", "#1c2420"
SATELLITE = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"

# Couleur d'une zone selon sa marge. Les seuils sont un choix d'affichage, pas un résultat.
URGENCES = [("aucune route à temps", None, "#8e0f1f", "#fff"), ("moins de 30 min", 30, "#e5342b", "#fff"),
            ("30 à 60 min", 60, "#ff8a1f", "#1c1206"), ("60 à 120 min", 120, "#f6cf3c", "#1c1206"),
            ("plus de 120 min", float("inf"), "#3fae6b", "#06180d")]


def urgence(priorite):
    """(texte, seuil, fond, encre) pour une ligne de l'ordre d'évacuation."""
    if priorite["no_route_in_time"]:
        return URGENCES[0]
    return next(u for u in URGENCES[1:] if priorite["margin_min"] < u[1])


def legende():
    """Légende affichée au-dessus de la carte."""
    puce = lambda c, t, forme="": f"<span><i style='background:{c};{forme}'></i>{t}</span>"
    trait = "height:4px;width:20px;border-radius:2px"
    return ("<div class='legende'>" + puce(ROUGE, "en feu") + puce(BRUN, "brûlé", "border:1px solid #8b817c")
            + puce(BLEU, "chemin proposé", trait) + puce(GRIS, "autre route", trait)
            + puce("#fff", "drone", "border-radius:50%;border:2px solid #7c8a90")
            + "<em>Marge des zones</em>" + "".join(puce(f, t) for t, _, f, _ in URGENCES) + "</div>")


def fond(site_id, satellite=False):
    boite = limites(site_id)
    centre = [(boite[0][i] + boite[1][i]) / 2 for i in (0, 1)]
    m = folium.Map(centre, zoom_start=13, tiles=None, control_scale=True, zoom_snap=0.25)
    if satellite:
        folium.TileLayer(SATELLITE, name="Satellite", max_zoom=17,
                         attr="Tiles © Esri, Maxar, Earthstar Geographics").add_to(m)
    else:
        folium.TileLayer("OpenStreetMap", name="Plan").add_to(m)
    m.fit_bounds(boite, padding=(4, 4))
    return m


def _etiquette(texte, fond_, encre):
    return folium.DivIcon(icon_size=(0, 0), icon_anchor=(0, 0), html=(
        f"<div style='transform:translate(-50%,-50%);width:max-content;background:{fond_};color:{encre};"
        f"border:2px solid #fff;border-radius:6px;padding:1px 7px;font:700 12px sans-serif;"
        f"box-shadow:0 1px 4px #000a'>{texte}</div>"))


def _drone(site_id, position, texte, couleur=ENCRE):
    return folium.Marker(vers_point(site_id, *position), tooltip=texte, icon=folium.DivIcon(
        icon_size=(0, 0), icon_anchor=(0, 0), html=(
            f"<div style='transform:translate(-50%,-50%);width:20px;height:20px;border-radius:50%;"
            f"background:#fff;border:2px solid {couleur};color:{couleur};font:700 11px/16px sans-serif;"
            f"text-align:center;box-sizing:border-box'>{texte.split()[-1]}</div>")))


def couche_patrouille(site_id, positions, choisi):
    g = folium.FeatureGroup("patrouille")
    folium.Rectangle(limites(site_id), color="#ff6a2b", weight=2, fill=False, interactive=False).add_to(g)
    for i, p in enumerate(positions):
        _drone(site_id, p, f"Drone {i + 1}", ROUGE if i == choisi else ENCRE).add_to(g)
    return g


def image_feu(etat, taille, agrandir=6):
    """Image transparente : rouge = en feu, brun = brûlé."""
    img = np.zeros((taille, taille, 4), np.uint8)
    for cle, couleur in (("burnt", (59, 51, 48, 205)), ("burning", (255, 74, 28, 225))):
        if etat[cle]:
            l, c = np.array(etat[cle]).T
            img[l, c] = couleur
    return img.repeat(agrandir, 0).repeat(agrandir, 1)


def couche_simulation(site_id, plan, etat, toutes_les_routes=True):
    g = folium.FeatureGroup("simulation")
    boite = limites(site_id)
    folium.Rectangle(boite, color="#ff6a2b", weight=2, fill=False, interactive=False).add_to(g)
    if etat["burning"] or etat["burnt"]:
        folium.raster_layers.ImageOverlay(image_feu(etat, plan["grid"]), boite).add_to(g)

    # Une route qui ne laisse pas assez de temps n'est jamais dessinée comme proposée.
    proposees = {p["route"] for p in etat["priorities"] if not p["no_route_in_time"]}
    for r in sorted(plan["routes"], key=lambda r: r["id"] in proposees):
        points = [vers_point(site_id, *case) for case in r["cells"]]
        if r["id"] in proposees:
            folium.PolyLine(points, color="#fff", weight=9, interactive=False).add_to(g)
            folium.PolyLine(points, color=BLEU, weight=5,
                            tooltip=f"Chemin proposé : {r['length_km']:.1f} km").add_to(g)
        elif toutes_les_routes:
            folium.PolyLine(points, color=GRIS, weight=2, dash_array="5 6", interactive=False).add_to(g)

    rang = {p["zone"]: (i, p) for i, p in enumerate(etat["priorities"], 1)}
    for z in plan["zones"]:
        texte, fond_, encre = z["name"], "#fff", ENCRE
        if z["id"] in rang:
            i, p = rang[z["id"]]
            texte, (_, _, fond_, encre) = f"{i}. {texte}", urgence(p)
        folium.Marker(vers_point(site_id, z["row"], z["col"]), icon=_etiquette(texte, fond_, encre)).add_to(g)
    if etat["minute"] >= 10:                       # les drones décollent à la minute 10
        for i, p in enumerate(etat["drones"]):
            _drone(site_id, p, f"Drone {i + 1}").add_to(g)
    return g
