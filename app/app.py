"""FireSight. Lancer avec : streamlit run app/app.py"""
import hashlib

import streamlit as st
from PIL import ImageDraw
from streamlit_folium import st_folium

import analyse
import carte
import scenarios as sc
import stockage
from detection.detecteur import ModeleAbsent

NOMS = {"feu": "Flammes", "fumee": "Fumée"}
VENTS = {"Nord": 0, "Nord-Est": 45, "Est": 90, "Sud-Est": 135, "Sud": 180, "Sud-Ouest": 225,
         "Ouest": 270, "Nord-Ouest": 315}
DETECTION, SIMULATION = "1. Détection", "2. Simulation et évacuation"
DIRECT = "Feu confirmé par l'opérateur"

st.set_page_config("FireSight", "🔥", layout="wide")
st.markdown("""<style>
.block-container{padding-top:3.2rem;padding-bottom:2rem}
h1{font-size:2.1rem!important;padding:0!important}
.zone{border:1px solid #d9dfd8;border-radius:8px;padding:.55rem .8rem;margin-bottom:.5rem}
.zone b{font-size:1.02rem}.zone span{color:#55605a;font-size:.9rem}
.verdict{border-radius:8px;padding:.7rem 1rem;margin-bottom:.8rem;border:2px solid}
.verdict b{font-size:1.2rem}
.verdict.alerte{border-color:#dc321e;background:#fdf1ee}.verdict.rien{border-color:#9aa69f;background:#f3f5f3}
.mesure{display:flex;align-items:center;gap:.8rem;margin:.25rem 0}.mesure span{width:5.5rem}
.mesure i{flex:1;height:.55rem;background:#e3e8e3;border-radius:4px;overflow:hidden}
.mesure u{display:block;height:100%}.mesure b{width:3rem;text-align:right}
.urgent{border:2px solid #dc321e;background:#fdf1ee}
</style>""", unsafe_allow_html=True)
s = st.session_state


# ---------- 1. Détection ----------
@st.cache_data(show_spinner=False, max_entries=20)
def analyser(contenu):
    return analyse.analyser(contenu)


def dessiner(image, zones):
    echelle = max(1, 1000 / image.width)
    image = image.resize((round(image.width * echelle), round(image.height * echelle)))
    d = ImageDraw.Draw(image)
    taille = image.width // 40
    for z in zones:
        couleur = carte.ROUGE if z["classe"] == "feu" else carte.BLEU
        x1, y1, x2, y2 = (v * echelle for v in z["boite"])
        d.rectangle((x1, y1, x2, y2), outline=couleur, width=max(3, image.width // 250))
        # Majuscules sans accent : la police fournie avec Pillow n'a pas le « é ».
        texte = f"{'FLAMMES' if z['classe'] == 'feu' else 'FUMEE'} {z['confiance']:.0%}"
        y = max(0, y1 - taille - 8)
        d.rectangle((x1, y, x1 + d.textlength(texte, font_size=taille) + 10, y + taille + 8), fill=couleur)
        d.text((x1 + 5, y + 2), texte, fill="white", font_size=taille)
    return image


def confirmer(site, numero, position):
    s.feu = {"site": site, "drone": numero + 1, "case": position}
    s.pop("direct", None)
    s.pop("secours", None)
    s.source, s.page, s.a_lancer = DIRECT, SIMULATION, True


def page_detection():
    gauche, droite = st.columns([1.5, 1], gap="large")
    with droite:
        st.subheader("Position du drone")
        site = st.selectbox("Zone surveillée", list(sc.lieux()), key="site",
                            format_func=sc.nom)
        positions = sc.drones_en_patrouille(site)
        numero = st.radio("Drone qui a envoyé la photo", range(len(positions)), key="drone", horizontal=True,
                          format_func=lambda i: f"Drone {i + 1}")
        st_folium(carte.fond(site), feature_group_to_add=carte.couche_patrouille(site, positions, numero),
                  key=f"patrouille_{site}", height=330, use_container_width=True, returned_objects=[])
        lat, lon = sc.vers_point(site, *positions[numero])
        st.caption(f"Drone {numero + 1} : {lat:.4f}, {lon:.4f} (position simulée)")

    with gauche:
        st.subheader("Photo reçue")
        fichier = st.file_uploader("Importer une image", type=["jpg", "jpeg", "png"])
        seuil = st.slider("Confiance minimale", 0.05, 0.90, 0.25, 0.05,
                          help="Plus bas : moins de feux manqués, mais plus de fausses alertes.")
        if not fichier:
            st.info("Importez une photo de forêt, avec ou sans feu.")
            return
        contenu = fichier.getvalue()
        try:
            image = analyse.ouvrir(contenu)
        except analyse.ImageRefusee as e:
            st.error(str(e))
            return
        try:
            with st.spinner("Analyse de la photo"):
                toutes = analyser(contenu)
        except ModeleAbsent:
            st.error("Le modèle de détection est introuvable (detection/modele/argan_guard.pt). "
                     "Aucune analyse n'a été faite.")
            return
        except ImportError:
            st.error("Ultralytics n'est pas installé : lancez pip install -r requirements.txt. "
                     "Aucune analyse n'a été faite.")
            return
        except Exception as e:
            st.error("L'analyse a échoué. Aucun résultat n'est affiché : essayez une autre photo.")
            st.caption(f"{type(e).__name__} : {e}")
            return
        empreinte = hashlib.sha256(contenu).hexdigest()
        if stockage.actif() and s.get("image") != empreinte:
            try:
                stockage.enregistrer(contenu, fichier.name.rsplit(".", 1)[-1].lower())
            except Exception as e:                       # la détection continue sans OBS
                st.warning(f"Image non enregistrée dans OBS : {e}")
        s.image = empreinte
        zones = [z for z in toutes if z["confiance"] >= seuil]
        niveau, titre, explication = analyse.verdict(zones)
        st.markdown(f"<div class='verdict {niveau}'><b>{titre}</b><br>{explication}</div>", unsafe_allow_html=True)
        st.image(dessiner(image, zones), width="stretch")
        for z in zones:
            couleur = carte.ROUGE if z["classe"] == "feu" else carte.BLEU
            st.markdown(f"<div class='mesure'><span>{NOMS[z['classe']]}</span><i><u style='width:"
                        f"{z['confiance']:.0%};background:{couleur}'></u></i><b>{z['confiance']:.0%}</b></div>",
                        unsafe_allow_html=True)
        if not zones and toutes:
            st.caption(f"{len(toutes)} zone(s) sous le seuil, la plus forte à {toutes[0]['confiance']:.0%}. "
                       "Baissez la confiance minimale pour les voir.")
        st.caption("Image non géolocalisée : position du drone simulée et confirmée par l'opérateur. "
                   + ("Image enregistrée dans OBS (Huawei Cloud)." if stockage.actif()
                      else "Image non conservée : stockage OBS non configuré."))
        st.button(f"Confirmer le feu au drone {numero + 1}" if zones else
                  f"Je vois un feu : confirmer au drone {numero + 1}", type="primary" if zones else "secondary",
                  on_click=confirmer, args=(site, numero, positions[numero]))


# ---------- 2. Simulation ----------
def lancer(feu, vitesse, vers):
    """Vrai moteur depuis la position du drone. En cas d'échec : scénario enregistré, annoncé à l'écran."""
    s.pop("direct", None)
    s.pop("secours", None)
    disponible, raison = sc.moteur_disponible()
    if disponible:
        texte = "Calcul de 120 minutes de feu"
        barre = st.progress(0., texte)
        try:
            s.direct = {"reglages": (vitesse, vers), **sc.calculer(
                feu["site"], *feu["case"], vitesse, VENTS[vers], avancement=lambda p: barre.progress(p, texte))}
            return
        except Exception as e:
            raison = f"{type(e).__name__} : {e}"
        finally:
            barre.empty()
    s.secours = {"site": sc.scenario_de_secours(feu["site"]), "raison": raison}


def donnees_direct():
    """(lieu affiché, données) pour le feu confirmé, ou None."""
    feu = s.get("feu")
    if not feu:
        st.info("Aucun feu confirmé. Passez par l'étape Détection, ou choisissez un scénario enregistré.")
        return None
    lat, lon = sc.vers_point(feu["site"], *feu["case"])
    st.success(f"Feu confirmé par l'opérateur : drone {feu['drone']}, {sc.nom(feu['site'])}, "
               f"{lat:.4f}, {lon:.4f} (position simulée).")
    a, b, c = st.columns([1, 1, 1], vertical_alignment="bottom")
    vitesse = a.slider("Vent (m/s)", 0, 20, 10, key="vent")
    vers = b.selectbox("Le vent pousse le feu vers", list(VENTS), index=2, key="vers")
    if c.button("Relancer avec ce vent", type="primary", width="stretch") or s.pop("a_lancer", False):
        s.pop("a_lancer", None)
        lancer(feu, vitesse, vers)
    if s.get("secours"):
        lieu = s.secours["site"]
        detail = ("Ce scénario est dans la même zone, mais son feu ne part pas du drone." if lieu == feu["site"]
                  else "Il n'existe pas de scénario enregistré pour cette zone : celui-ci montre un autre lieu.")
        st.error(f"Le calcul en direct n'a pas fonctionné. Scénario enregistré affiché : {sc.nom(lieu)}. {detail}")
        st.caption(s.secours["raison"])
        return lieu, enregistre(lieu)
    if not s.get("direct"):
        return None
    if s.direct["reglages"] != (vitesse, vers):
        st.warning("Le vent a changé : relancez pour mettre la carte à jour.")
    return feu["site"], s.direct


@st.cache_data(show_spinner=False)
def enregistre(site):
    return sc.charger(site)


def panneau(plan, etat):
    a, b, c = st.columns(3)
    a.metric("Minute", etat["minute"])
    b.metric("Surface (km²)", f"{etat['burnt_km2']:.2f}".replace(".", ","), help="Surface brûlée ou en feu")
    c.metric("Feu vu", f"{etat['fire_surface_seen_pct']:.0f} %", help="Part de la surface touchée vue par les drones")
    st.subheader("Ordre d'évacuation proposé")
    if not etat["priorities"]:
        st.info("En attente de la première observation. Les drones décollent à la minute 10.")
        return
    noms = {z["id"]: z["name"] for z in plan["zones"]}
    duree = {r["id"]: r["evac_min"] for r in plan["routes"]}
    for i, p in enumerate(etat["priorities"], 1):
        if p["no_route_in_time"]:
            texte = "AUCUNE ROUTE À TEMPS : prévenez les secours"
        else:
            texte = f"Marge : {'plus de ' if p['beyond_horizon'] else ''}{p['margin_min']:.0f} min"
        urgent = " urgent" if i == 1 or p["no_route_in_time"] else ""
        st.markdown(f"<div class='zone{urgent}'><b>{i}. {noms[p['zone']]}</b><br><span>{texte}. "
                    f"Évacuation : {duree[p['route']]:.0f} min</span></div>", unsafe_allow_html=True)
    st.caption("Marge = minutes avant que la route soit coupée (estimation prudente) moins minutes pour évacuer.")


def page_simulation():
    choix = [DIRECT, *sc.ENREGISTRES]
    s.setdefault("source", DIRECT if s.get("feu") else sc.ENREGISTRES[0])
    source = st.selectbox("Scénario", choix, key="source", format_func=lambda i: i if i == DIRECT else
                          f"Enregistré : {sc.nom(i)}")
    resultat = donnees_direct() if source == DIRECT else (source, enregistre(source))
    if not resultat:
        return
    site, donnees = resultat
    plan, etats = donnees["map"], donnees["states"]
    minutes = [e["minute"] for e in etats]
    minute = st.select_slider("Temps écoulé depuis le départ du feu (minutes)", minutes,
                              value=min(60, minutes[-1]), key=f"minute_{source}")
    etat = etats[minutes.index(minute)]
    gauche, droite = st.columns([1.9, 1], gap="large")
    with gauche:
        a, b = st.columns(2)
        satellite = a.toggle("Vue satellite", key="satellite")
        routes = b.toggle("Montrer toutes les routes", value=True, key="routes")
        st_folium(carte.fond(site, satellite), height=600, use_container_width=True, returned_objects=[],
                  feature_group_to_add=carte.couche_simulation(site, plan, etat, routes),
                  key=f"carte_{site}_{satellite}")
        st.caption("Rouge : en feu. Brun : brûlé. Bleu : chemin proposé. Pointillés : autres routes. Ronds : drones. "
                   "Les routes sont fabriquées par le programme : elles ne suivent pas les vraies routes de la carte.")
    with droite:
        panneau(plan, etat)


# ---------- Page ----------
s.setdefault("page", DETECTION)
s.setdefault("site", sc.ENREGISTRES[0])
s.setdefault("drone", 0)
# Streamlit oublie les choix d'une page non affichée : on les garde.
for cle in ("site", "drone", "source", "satellite", "routes"):
    if cle in s:
        s[cle] = s[cle]
st.title("FireSight")
st.caption("Voir le feu, prévoir sa route, évacuer à temps.")
st.warning("Simulation sur données réelles de relief et de végétation. Drones, positions, feu et routes simulés. "
           "Décision validée par l'opérateur.")
st.segmented_control("Étape", [DETECTION, SIMULATION], key="page", required=True, label_visibility="collapsed")
if s.page == DETECTION:
    page_detection()
else:
    page_simulation()
st.divider()
st.caption("Équipe Vortex, Huawei ICT Competition 2026-2027. Code public : github.com/rihab-lam/huawei_ict. "
           "Données : ESA WorldCover 2021 (CC BY 4.0), Copernicus DEM GLO-30, D-Fire, © OpenStreetMap.")
