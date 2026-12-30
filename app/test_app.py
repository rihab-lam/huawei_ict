"""Lancer avec : python -m pytest app"""
import io
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from streamlit.testing.v1 import AppTest

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import analyse
import carte
import scenarios as sc


@pytest.fixture
def app():
    return AppTest.from_file(str(ICI / "app.py"), default_timeout=120)


def test_position_sur_la_carte():
    for site in sc.ENREGISTRES:
        (sud, ouest), (nord, est) = sc.limites(site)
        centre = sc.vers_point(site, 63.5, 63.5)
        assert centre == pytest.approx([sc.lieux()[site]["lat"], sc.lieux()[site]["lon"]], abs=1e-6)
        haut_gauche = sc.vers_point(site, 0, 0)
        assert sud < haut_gauche[0] < nord and ouest < haut_gauche[1] < est
        assert haut_gauche[0] > centre[0] and haut_gauche[1] < centre[1]


@pytest.mark.parametrize("site", list(sc.lieux()))
def test_drones_sur_une_case_qui_brule(site):
    monde = sc.load_world(site)
    positions = sc.drones_en_patrouille(site)
    assert len(set(positions)) == 3
    for l, c in positions:
        assert monde.fuel[l, c] > 0.5
        assert all(np.hypot(l - z["row"], c - z["col"]) >= 10 for z in monde.zones)


def test_route_trop_tard_jamais_proposee():
    d = sc.charger("gr_evia")
    etat = dict(d["states"][30])
    etat["priorities"] = [dict(p, no_route_in_time=True) for p in etat["priorities"]]
    lignes = [e for e in carte.couche_simulation("gr_evia", d["map"], etat)._children.values()
              if e._name == "PolyLine"]
    assert lignes and all(e.options["color"] != carte.BLEU for e in lignes)


def test_scenarios_enregistres(app):
    app.session_state["page"] = "2. Simulation et évacuation"
    app.run()
    for site in sc.ENREGISTRES:
        app.selectbox(key="source").select(site).run()
        assert not app.exception
        etat = next(e for e in sc.charger(site)["states"] if e["minute"] == 60)
        assert app.metric[0].value == "60"
        premiere = etat["priorities"][0]["zone"]
        assert any(f"1. Zone {'ABCD'[premiere]}" in m.value for m in app.markdown)


def test_feu_confirme_lance_le_moteur(app):
    pytest.importorskip("mindspore")
    app.session_state["feu"] = {"site": "gr_evia", "drone": 2, "case": sc.drones_en_patrouille("gr_evia")[1]}
    app.session_state["page"], app.session_state["source"] = "2. Simulation et évacuation", "Feu confirmé par l'opérateur"
    app.run()
    next(b for b in app.button if b.label == "Lancer la simulation").click().run()
    assert not app.exception and not app.error
    direct = app.session_state["direct"]
    assert direct["states"][0]["burning"] == [list(sc.drones_en_patrouille("gr_evia")[1])]
    assert [e["minute"] for e in direct["states"]] == list(range(121))
    assert app.metric[0].value == "60"


# ---------- Détection ----------
def octets(image, format="PNG"):
    f = io.BytesIO()
    image.save(f, format)
    return f.getvalue()


@pytest.mark.parametrize("contenu, attendu", [
    (b"", "vide"), (b"pas une image", "lisible"), (octets(Image.new("RGB", (20, 20))), "trop petite"),
    (octets(Image.effect_noise((400, 400), 90).convert("RGB"), "JPEG")[:3000], "abîmée"),
    (octets(Image.new("1", (9000, 9000))), "trop grande")])
def test_mauvais_fichiers_refuses(contenu, attendu):
    with pytest.raises(analyse.ImageRefusee, match=attendu):
        analyse.ouvrir(contenu)


def test_formats_acceptes():
    for mode in ("RGBA", "L", "P"):
        assert analyse.ouvrir(octets(Image.new(mode, (100, 80)))).mode == "RGB"


def test_verdict():
    zone = lambda c: {"classe": c, "confiance": .5, "boite": [0, 0, 9, 9]}
    assert analyse.verdict([])[0] == "rien"
    assert "flammes et fumée" in analyse.verdict([zone("feu"), zone("fumee")])[1]
    assert analyse.verdict([zone("fumee")])[1] == "ALERTE : fumée signalée"


def importer(app, contenu, nom="photo.jpg", type_="image/jpeg"):
    app.run()
    app.file_uploader[0].upload(nom, contenu, type_).run()
    return app


def test_photo_sans_feu(app):
    pytest.importorskip("ultralytics")
    from ultralytics.utils import ASSETS               # photo de rue fournie avec Ultralytics
    importer(app, (ASSETS / "bus.jpg").read_bytes())
    assert not app.exception and not app.error
    assert any("Rien de signalé" in m.value for m in app.markdown)


def test_fichier_illisible_dans_l_app(app):
    importer(app, b"pas une image")
    assert not app.exception and "lisible" in app.error[0].value


@pytest.mark.parametrize("photo, attendu", [
    ("fumee-benton-2018.jpg", "fumée"), ("fumee-cameron-peak.jpg", "fumée"),
    ("fumee-vue-aerienne.jpg", "fumée"), ("foret-sans-feu-pyrenees.jpg", "Rien")])
def test_photos_de_demo(photo, attendu):
    pytest.importorskip("ultralytics")
    zones = analyse.analyser((sc.RACINE / "demo_photos" / photo).read_bytes())
    assert attendu in analyse.verdict([z for z in zones if z["confiance"] >= .25])[1]
