"""Prépare un échantillon de D-Fire en trois groupes : apprentissage, ajustement, test.

    python detection/preparer_donnees.py CHEMIN_DFIRE --nombre 1500

CHEMIN_DFIRE est le dossier décompressé. Le script y cherche les dossiers
train, val et test (chacun avec images/ et labels/).

Les images de test viennent uniquement du dossier test de D-Fire. Les images
presque identiques (même vidéo) sont retirées, pour que le test reste honnête.
"""
import argparse
import json
import random
import shutil
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

ICI = Path(__file__).resolve().parent
CLASSES = {0: "fumee", 1: "feu"}          # ordre utilisé par D-Fire
EXTENSIONS = {".jpg", ".jpeg", ".png"}


def categorie(etiquette):
    """Ce que montre l'image, d'après son fichier d'annotations YOLO."""
    lignes = etiquette.read_text().split("\n") if etiquette.exists() else []
    vues = {int(float(x.split()[0])) for x in lignes if x.strip()}
    if not vues <= set(CLASSES):
        raise ValueError(f"Classe inconnue dans {etiquette} : {vues}")
    return {(): "rien", (0,): "fumee", (1,): "feu", (0, 1): "feu et fumee"}[tuple(sorted(vues))]


def empreinte(image):
    """Résumé de 64 bits : deux images presque identiques ont presque le même."""
    petit = np.asarray(Image.open(image).convert("L").resize((9, 8)), dtype=np.int16)
    return int("".join("1" if b else "0" for b in (petit[:, 1:] > petit[:, :-1]).ravel()), 2)


def trouver(racine, noms):
    """Images d'un groupe. D-Fire existe sous plusieurs rangements."""
    for nom in noms:
        for dossier in sorted(racine.rglob(nom)):
            if (dossier / "images").is_dir() and (dossier / "labels").is_dir():
                return [(i, dossier / "labels" / f"{i.stem}.txt")
                        for i in sorted((dossier / "images").iterdir())
                        if i.suffix.lower() in EXTENSIONS]
    return []


def choisir(paires, nombre, hasard, deja_vues, ecart=5):
    """Tire autant d'images de chaque catégorie, sans image presque identique."""
    groupes = {}
    for image, etiquette in paires:
        groupes.setdefault(categorie(etiquette), []).append((image, etiquette))
    for g in groupes.values():
        hasard.shuffle(g)
    choix, compte = [], Counter()
    while len(choix) < nombre and any(groupes.values()):
        for nom in sorted(groupes):
            while groupes[nom] and len(choix) < nombre:
                image, etiquette = groupes[nom].pop()
                e = empreinte(image)
                if any((e ^ autre).bit_count() <= ecart for autre in deja_vues):
                    continue
                deja_vues.append(e)
                choix.append((image, etiquette))
                compte[nom] += 1
                break
    return choix, dict(compte)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("dfire", type=Path)
    p.add_argument("--nombre", type=int, default=1500)
    p.add_argument("--sortie", type=Path, default=ICI / "images")
    a = p.parse_args()
    if a.sortie.exists() and any(a.sortie.iterdir()):
        raise SystemExit(f"{a.sortie} contient déjà des images. Choisissez --sortie ou videz-le.")

    hasard = random.Random(0)
    train, test = trouver(a.dfire, ["train"]), trouver(a.dfire, ["test"])
    val = trouver(a.dfire, ["val", "valid"])
    if not train or not test:
        raise SystemExit("Dossiers train et test introuvables, avec images/ et labels/ dedans.")
    if not val:                            # certaines versions n'ont pas d'ajustement
        hasard.shuffle(train)
        coupe = len(train) // 7
        val, train = train[:coupe], train[coupe:]

    vues, bilan = [], {}
    # Le test est choisi en premier : aucune image proche ne va dans l'apprentissage.
    for nom, paires, part in (("test", test, .15), ("ajustement", val, .15), ("apprentissage", train, .70)):
        choix, compte = choisir(paires, round(a.nombre * part), hasard, vues)
        for image, etiquette in choix:
            for source, sous in ((image, "images"), (etiquette, "labels")):
                cible = a.sortie / nom / sous
                cible.mkdir(parents=True, exist_ok=True)
                if source.exists():
                    shutil.copy(source, cible / source.name)
        bilan[nom] = {"images": len(choix), **compte}

    (a.sortie / "donnees.yaml").write_text(
        f"path: {a.sortie.resolve().as_posix()}\ntrain: apprentissage/images\nval: ajustement/images\n"
        "test: test/images\nnames:\n" + "".join(f"  {k}: {v}\n" for k, v in CLASSES.items()))
    (ICI / "resultats").mkdir(exist_ok=True)
    (ICI / "resultats" / "repartition.json").write_text(json.dumps(bilan, indent=2, ensure_ascii=False), "utf-8")
    print(json.dumps(bilan, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
