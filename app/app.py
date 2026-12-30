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
.block-container{padding-top:1.1rem;padding-bottom:1.5rem;max-width:1500px}
header[data-testid=stHeader]{background:transparent;height:0}
.marque{display:flex;align-items:center;gap:.8rem}.marque svg{width:44px;height:44px;flex:none}
.marque b{font-size:1.75rem;line-height:1.1;letter-spacing:.01em}
.marque small{display:block;color:#a3b0b4;font-size:.86rem;font-weight:400}
.etapes{display:flex;align-items:center;gap:.5rem;padding-top:.35rem}
.etapes span{display:flex;align-items:center;gap:.45rem;color:#93a1a6;font-size:.95rem;white-space:nowrap}
.etapes span i{width:26px;height:26px;border-radius:50%;border:2px solid #46555c;display:grid;place-items:center;
 font:700 .8rem sans-serif}
.etapes .faite{color:#e9eeec}.etapes .faite i{background:#2f7d50;border-color:#2f7d50;color:#fff}
.etapes .active{color:#ff8a55;font-weight:700}.etapes .active i{background:#ff6a2b;border-color:#ff6a2b;color:#1c0d05}
.etapes hr{flex:1;min-width:14px;max-width:46px;border:0;border-top:2px solid #35444b;margin:0}
.simule{margin:.35rem 0 .5rem;background:#2b2110;border:1px solid #6b5120;color:#ffd58a;border-radius:8px;padding:.45rem .9rem;font-size:.92rem}
.legende{display:flex;flex-wrap:wrap;gap:.35rem .95rem;align-items:center;font-size:.84rem;color:#cfd8d5;
 background:#1a2429;border:1px solid #2c393f;border-radius:8px;padding:.45rem .8rem}
.legende span{display:flex;align-items:center;gap:.38rem;white-space:nowrap}
.legende i{width:13px;height:13px;border-radius:3px;box-sizing:border-box}
.legende em{color:#a3b0b4;border-left:1px solid #46555c;padding-left:.9rem}
.zone{display:flex;justify-content:space-between;align-items:center;gap:.8rem;background:#1a2429;
 border:1px solid #2c393f;border-radius:10px;padding:.65rem .8rem;margin-bottom:.5rem}
.zone b{font-size:1.05rem}.zone span{color:#a3b0b4;font-size:.88rem}
.zone strong{border-radius:7px;padding:.3rem .6rem;font-size:.98rem;text-align:center;white-space:nowrap}
.verdict{border-radius:10px;padding:.7rem 1rem;margin-bottom:.8rem;border:2px solid}
.verdict b{font-size:1.2rem}
.verdict.alerte{border-color:#e5342b;background:#35150f}.verdict.rien{border-color:#46555c;background:#1a2429}
.mesure{display:flex;align-items:center;gap:.8rem;margin:.25rem 0}.mesure span{width:5.5rem}
.mesure i{flex:1;height:.55rem;background:#2c393f;border-radius:4px;overflow:hidden}
.mesure u{display:block;height:100%}.mesure b{width:3rem;text-align:right}
.feu{color:#cfd8d5;font-size:.95rem}
div[data-testid=stMetric]{background:#1a2429}
@media(max-width:640px){div[data-testid=stColumn]:has(>div div[data-testid=stMetric]){min-width:calc(50% - .5rem)!important;flex:1 1 calc(50% - .5rem)!important}
 .etapes{gap:.3rem;padding:.2rem 0 .7rem}.etapes hr{min-width:6px}.etapes span{font-size:.82rem}}
</style>""", unsafe_allow_html=True)
LOGO = ("<svg viewBox='0 0 48 48' aria-hidden='true'><circle cx='24' cy='24' r='22' fill='none' stroke='#ff6a2b' "
        "stroke-width='2.5'/><path d='M24 1v8M24 39v8M1 24h8M39 24h8' stroke='#ff6a2b' stroke-width='2.5'/>"
        "<path d='M25 11c1 6 9 9 9 17a10 10 0 0 1-20 0c0-5 3-7 4-11 2 2 3 3 3 5 3-3 4-6 4-11z' fill='#ff6a2b'/>"
        "<path d='M24 25c1 3 4 4 4 7a4 4 0 0 1-8 0c0-3 3-4 4-7z' fill='#ffd58a'/></svg>")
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
    s.lecture = False


def page_detection():
    gauche, droite = st.columns([1.7, 1], gap="medium")
    with droite:
        st.subheader("Position du drone")
        site = st.selectbox("Zone surveillée", list(sc.lieux()), key="site",
                            format_func=sc.nom)
        positions = sc.drones_en_patrouille(site)
        numero = st.radio("Drone qui a envoyé la photo", range(len(positions)), key="drone", horizontal=True,
                          format_func=lambda i: f"Drone {i + 1}")
        st_folium(carte.fond(site), feature_group_to_add=carte.couche_patrouille(site, positions, numero),
                  key=f"patrouille_{site}", height=420, use_container_width=True, returned_objects=[])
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
    st.markdown(f"<div class='feu'>Feu confirmé par l'opérateur : <b>drone {feu['drone']}</b>, "
                f"{sc.nom(feu['site'])}, {lat:.4f}, {lon:.4f} (position simulée).</div>", unsafe_allow_html=True)
    a, b, c = st.columns([1.4, 1, 1], vertical_alignment="bottom")
    vitesse = a.slider("Vent (m/s)", 0, 20, 10, key="vent")
    vers = b.selectbox("Le vent pousse le feu vers", list(VENTS), index=2, key="vers")
    if c.button("Relancer avec ce vent", width="stretch") or s.pop("a_lancer", False):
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


def indicateurs(plan, etat):
    noms = {z["id"]: z["name"] for z in plan["zones"]}
    a, b, c, d = st.columns(4)
    a.metric("Minute", etat["minute"], border=True)
    b.metric("Surface touchée (km²)", f"{etat['burnt_km2']:.2f}".replace(".", ","), border=True,
             help="Surface brûlée ou en feu, dans la simulation")
    c.metric("Feu vu par les drones", f"{etat['fire_surface_seen_pct']:.0f} %", border=True)
    d.metric("Zone prioritaire", noms[etat["priorities"][0]["zone"]] if etat["priorities"] else "En attente",
             border=True)


def panneau(plan, etat):
    st.subheader("Ordre d'évacuation proposé")
    if not etat["priorities"]:
        st.info("En attente de la première observation. Les drones décollent à la minute 10.")
        return
    noms = {z["id"]: z["name"] for z in plan["zones"]}
    duree = {r["id"]: r["evac_min"] for r in plan["routes"]}
    for i, p in enumerate(etat["priorities"], 1):
        _, _, fond, encre = carte.urgence(p)
        if p["no_route_in_time"]:
            marge, detail = "ALERTE", "Aucune route à temps : prévenez les secours"
        else:
            marge = f"{'+ de ' if p['beyond_horizon'] else ''}{p['margin_min']:.0f} min"
            detail = f"Il faut {duree[p['route']]:.0f} min pour évacuer"
        st.markdown(f"<div class='zone'><div><b>{i}. {noms[p['zone']]}</b><br><span>{detail}</span></div>"
                    f"<strong style='background:{fond};color:{encre}'>{marge}</strong></div>", unsafe_allow_html=True)
    st.caption("La couleur montre la marge : minutes avant que la route soit coupée (estimation prudente du réseau "
               "MindSpore) moins minutes pour évacuer. L'opérateur valide chaque départ.")


PAS_LECTURE, PAUSE_LECTURE = 2, 0.8          # minutes simulées par image, secondes entre deux images


def basculer_lecture(cle, derniere):
    s.lecture = not s.get("lecture")
    if s.lecture and s[cle] >= derniere:     # déjà à la fin : on repart du début
        s[cle] = 0


def tableau_de_bord(site, donnees, cle):
    """Curseur, indicateurs, carte et ordre d'évacuation. Se redessine seul pendant la lecture."""
    plan, etats = donnees["map"], donnees["states"]
    minutes = [e["minute"] for e in etats]
    s.setdefault(cle, min(60, minutes[-1]))
    if s.get("lecture") and s.pop("image_montree", False):
        s[cle] = min(s[cle] + PAS_LECTURE, minutes[-1])
        if s[cle] == minutes[-1]:
            s.lecture = False
            st.rerun()                       # arrête la minuterie
    a, b = st.columns([1, 6], vertical_alignment="bottom")
    if a.button("Pause" if s.get("lecture") else "Lecture", type="primary", width="stretch", key="bouton_lecture",
                icon=":material/pause:" if s.get("lecture") else ":material/play_arrow:",
                on_click=basculer_lecture, args=(cle, minutes[-1])):
        st.rerun()                           # démarre ou arrête la minuterie
    minute = b.select_slider("Minutes depuis le départ du feu", minutes, key=cle)
    etat = etats[minutes.index(minute)]
    etape = 3 if etat["priorities"] else 2
    if s.get("etape") != etape:
        s.etape = etape
        st.rerun()                           # met à jour l'en-tête

    indicateurs(plan, etat)
    gauche, droite = st.columns([2.3, 1], gap="medium")
    with gauche:
        st.markdown(carte.legende(), unsafe_allow_html=True)
        st_folium(carte.fond(site, s.fond == "Satellite"), height=600, use_container_width=True, returned_objects=[],
                  feature_group_to_add=carte.couche_simulation(site, plan, etat, s.routes),
                  key=f"carte_{site}_{s.fond}")
        st.caption("Les routes sont fabriquées par le programme : elles ne suivent pas les vraies routes de la carte.")
    with droite:
        panneau(plan, etat)
    s.image_montree = True


def page_simulation():
    s.setdefault("source", DIRECT if s.get("feu") else sc.ENREGISTRES[0])
    a, b, c = st.columns([2.2, 1, 1], vertical_alignment="bottom")
    source = a.selectbox("Scénario", [DIRECT, *sc.ENREGISTRES], key="source", format_func=lambda i: i if i == DIRECT
                         else f"Enregistré : {sc.nom(i)}")
    b.segmented_control("Fond de carte", ["Satellite", "Plan"], key="fond", required=True)
    c.toggle("Toutes les routes", key="routes")
    resultat = donnees_direct() if source == DIRECT else (source, enregistre(source))
    if not resultat:
        s.etape, s.lecture = 2, False
        return
    site, donnees = resultat
    st.fragment(tableau_de_bord, run_every=PAUSE_LECTURE if s.get("lecture") else None)(
        site, donnees, f"minute_{source}")


def entete():
    active = 1 if s.page == DETECTION else s.get("etape", 2)
    rendu = []
    for i, nom in enumerate(("Détecter", "Simuler", "Évacuer"), 1):
        # Une étape est cochée seulement si elle a vraiment été faite.
        faite = i < active and (i > 1 or s.get("feu") and s.get("source") == DIRECT)
        classe = "active" if i == active else "faite" if faite else ""
        rendu.append(f"<span class='{classe}'><i>{'✓' if faite else i}</i>{nom}</span>")
    a, b, c = st.columns([1.5, 1.5, 1.3], vertical_alignment="center")
    a.markdown(f"<div class='marque'>{LOGO}<div><b>FireSight</b><small>Voir le feu, prévoir sa route, évacuer à "
               "temps</small></div></div>", unsafe_allow_html=True)
    b.markdown(f"<div class='etapes'>{'<hr>'.join(rendu)}</div>", unsafe_allow_html=True)
    c.segmented_control("Page", [DETECTION, SIMULATION], key="page", required=True, label_visibility="collapsed")
    st.markdown("<div class='simule'><b>Simulation.</b> Relief et végétation réels. Drones, positions, feu et routes "
                "simulés. Décision validée par l'opérateur.</div>", unsafe_allow_html=True)


# ---------- Page ----------
s.setdefault("page", DETECTION)
s.setdefault("site", sc.ENREGISTRES[0])
s.setdefault("drone", 0)
s.setdefault("fond", "Satellite")
s.setdefault("routes", True)
# Streamlit oublie les choix d'une page non affichée : on les garde.
for cle in ("site", "drone", "source", "fond", "routes"):
    if cle in s:
        s[cle] = s[cle]
entete()
if s.page == DETECTION:
    s.lecture = False
    page_detection()
else:
    page_simulation()
st.caption("Équipe Vortex, Huawei ICT Competition 2026-2027. Code public : github.com/rihab-lam/huawei_ict. "
           "Données : ESA WorldCover 2021 (CC BY 4.0), Copernicus DEM GLO-30, D-Fire, © OpenStreetMap, Esri.")
