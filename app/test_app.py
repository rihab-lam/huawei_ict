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
        app.session_state["source"] = site
        app.run()
        assert not app.exception
        etat = next(e for e in sc.charger(site)["states"] if e["minute"] == 60)
        assert app.metric[0].value == "60"
        premiere = etat["priorities"][0]["zone"]
        assert any(f"1. Zone {'ABCD'[premiere]}" in m.value for m in app.markdown)


def confirmer_une_photo(app, site, drone):
    """Le vrai parcours : lieu, drone, photo, puis le bouton de confirmation."""
    app.run()
    app.selectbox(key="site").select(site).run()
    app.radio(key="drone").set_value(drone).run()
    photo = (sc.RACINE / "demo_photos" / "fumee-benton-2018.jpg").read_bytes()
    app.file_uploader[0].upload("photo.jpg", photo, "image/jpeg").run()
    next(b for b in app.button if b.label == f"Confirmer le feu au drone {drone + 1}").click().run()
    return app


def test_photo_confirmee_lance_le_moteur(app):
    pytest.importorskip("mindspore")
    pytest.importorskip("ultralytics")
    confirmer_une_photo(app, "gr_evia", 1)
    assert not app.exception and not app.error
    etats = app.session_state["direct"]["states"]
    assert etats[0]["burning"] == [list(sc.drones_en_patrouille("gr_evia")[1])]     # position du drone choisi
    assert [e["minute"] for e in etats] == list(range(121))
    assert app.metric[0].value == "60" and any("<b>drone 2</b>" in m.value for m in app.markdown)


@pytest.mark.parametrize("site, message", [("gr_evia", "même zone"), ("fr_var", "autre lieu")])
def test_secours_annonce_si_le_moteur_echoue(app, monkeypatch, site, message):
    pytest.importorskip("ultralytics")
    monkeypatch.setattr(sc, "moteur_disponible", lambda: (False, "panne simulée"))
    confirmer_une_photo(app, site, 0)
    assert not app.exception
    assert "Scénario enregistré affiché" in app.error[0].value and message in app.error[0].value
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


def test_meme_nombre_de_drones_partout():
    for site in sc.ENREGISTRES:
        assert len(sc.drones_en_patrouille(site)) == sc.DRONE_COUNT
        assert all(len(e["drones"]) == sc.DRONE_COUNT for e in sc.charger(site)["states"])


def test_couleur_selon_la_marge():
    p = lambda marge, sans=False: {"margin_min": marge, "no_route_in_time": sans}
    noms = [carte.urgence(x)[0] for x in (p(-4, True), p(0), p(29.9), p(30), p(60), p(120), p(170))]
    assert noms == ["aucune route à temps", "moins de 30 min", "moins de 30 min", "30 à 60 min", "60 à 120 min",
                    "plus de 120 min", "plus de 120 min"]


def test_lecture_avance_puis_s_arrete_a_la_fin(app):
    app.session_state["page"], app.session_state["source"] = "2. Simulation et évacuation", "gr_evia"
    app.session_state["minute_gr_evia"] = 116
    app.run()
    bouton = lambda: app.button(key="bouton_lecture")
    assert bouton().label == "Lecture"
    bouton().click().run()
    vues = [app.metric[0].value]
    for _ in range(3):                       # la minuterie n'existe pas ici : chaque run joue une image
        app.run()
        vues.append(app.metric[0].value)
    assert not app.exception
    assert vues[-1] == "120" and [int(v) for v in vues] == sorted(int(v) for v in vues)
    assert bouton().label == "Lecture"       # arrêtée toute seule
    bouton().click().run()
    assert int(app.metric[0].value) <= 4 and bouton().label == "Pause"      # repart du début
    bouton().click().run()
    assert bouton().label == "Lecture"


def test_choix_du_theme(app):
    from streamlit import config
    app.run()
    assert app.session_state["theme"] == "Sombre"
    for nom, fond in (("Clair", "#ffffff"), ("Sombre", "#0e1417")):
        app.session_state["theme"] = nom
        app.run()
        assert not app.exception and config.get_option("theme.backgroundColor") == fond
        assert any("--carte:" in m.value for m in app.markdown)


def test_pas_de_petits_textes_gris_mais_a_propos_complet(app):
    for page in ("1. Détection", "2. Simulation et évacuation"):
        app.session_state["page"] = page
        app.run()
        assert not app.caption
        assert any("sont simulés" in m.value and "ESA WorldCover" in m.value for m in app.markdown)


def test_position_de_chaque_drone_et_exemple_sans_feu(app):
    app.run()
    choix = app.radio(key="drone").options
    assert len(choix) == 3 and choix[0] == "Drone 1 : 30,6815° N, 9,4902° O"
    app.session_state["page"] = "2. Simulation et évacuation"
    app.run()
    assert not app.selectbox and app.metric[1].value.endswith(" ha")
    assert any("Exemple enregistré" in m.value for m in app.markdown)
    assert not any("pour évacuer</span>" in m.value for m in app.markdown)
