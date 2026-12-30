"""Mesure le modèle sur les images de test, jamais vues pendant l'entraînement.

    python detection/evaluer.py

Écrit resultats/mesures.json, resultats/erreurs.csv et deux planches d'images.
"""
import argparse
import csv
import json
from pathlib import Path

from PIL import Image, ImageDraw
from ultralytics import YOLO

ICI = Path(__file__).resolve().parent
COULEURS = {"fumee": "#257de0", "feu": "#dc321e"}


def planche(images, zones, sortie, cote=320, colonnes=4):
    """Mosaïque d'images avec les zones trouvées par le modèle."""
    if not images:
        return
    hauteur = cote * 3 // 4
    lignes = (len(images) + colonnes - 1) // colonnes
    fond = Image.new("RGB", (cote * colonnes, hauteur * lignes), "white")
    for i, chemin in enumerate(images):
        im = Image.open(chemin).convert("RGB")
        d = ImageDraw.Draw(im)
        trait = max(2, im.width // 150)
        for nom, _, b in zones[chemin]:
            d.rectangle(b, outline=COULEURS.get(nom, "#dc321e"), width=trait)
        im.thumbnail((cote - 6, hauteur - 6))
        fond.paste(im, (i % colonnes * cote + 3, i // colonnes * hauteur + 3))
    fond.save(sortie, quality=88)


def bien_placee(zones, etiquette, noms, taille):
    """Vrai si au moins une zone recouvre une vraie zone de même classe (IoU >= 0,5)."""
    largeur, hauteur = taille
    for ligne in etiquette.read_text().splitlines():
        c, x, y, l, h = (float(v) for v in ligne.split()[:5])
        g, t, d, b = (x - l / 2) * largeur, (y - h / 2) * hauteur, (x + l / 2) * largeur, (y + h / 2) * hauteur
        for nom, _, z in zones:
            commun = max(0, min(d, z[2]) - max(g, z[0])) * max(0, min(b, z[3]) - max(t, z[1]))
            total = (d - g) * (b - t) + (z[2] - z[0]) * (z[3] - z[1]) - commun
            if nom == noms[int(c)] and commun >= total / 2:
                return True
    return False


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--donnees", type=Path, default=ICI / "images" / "donnees.yaml")
    p.add_argument("--modele", type=Path, default=ICI / "modele" / "argan_guard.pt")
    p.add_argument("--taille", type=int, default=640)
    p.add_argument("--confiance", type=float, default=0.25, help="seuil utilisé dans l'app")
    a = p.parse_args()
    sortie = ICI / "resultats"
    sortie.mkdir(exist_ok=True)

    modele = YOLO(str(a.modele))
    m = modele.val(data=str(a.donnees), split="test", imgsz=a.taille, plots=False, verbose=False,
                   project=str(ICI / "essais"), name="test")
    classes = {modele.names[int(c)]: {
        "precision": round(float(m.box.p[i]), 3), "rappel": round(float(m.box.r[i]), 3),
        "mAP50": round(float(m.box.ap50[i]), 3)} for i, c in enumerate(m.box.ap_class_index)}

    # Question du jury : sur combien d'images l'alerte est-elle juste ?
    dossier = a.donnees.parent / "test"
    compte = {"feu_ou_fumee_signale": 0, "feu_ou_fumee_manque": 0, "fausse_alerte": 0, "rien_et_silence": 0}
    placees = set()
    zones, erreurs = {}, []
    for chemin in sorted((dossier / "images").iterdir()):
        etiquette = dossier / "labels" / f"{chemin.stem}.txt"
        vrai = etiquette.exists() and bool(etiquette.read_text().strip())
        r = modele.predict(str(chemin), conf=a.confiance, imgsz=a.taille, verbose=False)[0]
        zones[chemin] = [(r.names[int(c)], float(s), [float(v) for v in b])
                         for c, s, b in zip(r.boxes.cls, r.boxes.conf, r.boxes.xyxy)]
        vu = bool(zones[chemin])
        nom = {(1, 1): "feu_ou_fumee_signale", (1, 0): "feu_ou_fumee_manque",
               (0, 1): "fausse_alerte", (0, 0): "rien_et_silence"}[(int(vrai), int(vu))]
        compte[nom] += 1
        if vrai and vu and bien_placee(zones[chemin], etiquette, modele.names, r.orig_shape[::-1]):
            placees.add(chemin)
        if vrai != vu:
            erreurs.append((chemin, nom, max((z[1] for z in zones[chemin]), default=0)))

    with open(sortie / "erreurs.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["image", "erreur", "confiance"])
        w.writerows((c.name, n, round(s, 3)) for c, n, s in erreurs)
    faux = sorted((e for e in erreurs if e[1] == "fausse_alerte"), key=lambda e: -e[2])[:8]
    justes = sorted(placees)[::max(1, len(placees) // 8)][:8]
    planche([e[0] for e in faux], zones, sortie / "fausses_alertes.jpg")
    planche(justes, zones, sortie / "exemples.jpg")
    mesures = {"images_de_test": len(zones), "taille": a.taille,
               "precision": round(float(m.box.mp), 3), "rappel": round(float(m.box.mr), 3),
               "mAP50": round(float(m.box.map50), 3), "mAP50_95": round(float(m.box.map), 3),
               "par_classe": classes, "seuil_de_confiance": a.confiance, "par_image": compte,
               "signale_et_bien_place": len(placees)}
    (sortie / "mesures.json").write_text(json.dumps(mesures, indent=2, ensure_ascii=False), "utf-8")
    print(json.dumps(mesures, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
