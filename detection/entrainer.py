"""Entraîne YOLO11n sur les images préparées.

    python detection/entrainer.py --tours 50 --taille 640

Sur Colab ou ModelArts, le GPU est utilisé automatiquement s'il existe.
Le meilleur modèle est copié dans detection/modele/argan_guard.pt.
"""
import argparse
import json
import shutil
import time
from pathlib import Path

import torch
from ultralytics import YOLO

ICI = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--donnees", type=Path, default=ICI / "images" / "donnees.yaml")
    p.add_argument("--tours", type=int, default=50)
    p.add_argument("--taille", type=int, default=640, help="côté des images en pixels")
    p.add_argument("--lot", type=int, default=16)
    p.add_argument("--base", default="yolo11n.pt", help="modèle de départ")
    a = p.parse_args()

    debut = time.time()
    modele = YOLO(a.base)
    modele.train(data=str(a.donnees), epochs=a.tours, imgsz=a.taille, batch=a.lot, seed=0,
                 device=0 if torch.cuda.is_available() else "cpu", workers=2, plots=True,
                 project=str(ICI / "essais"), name="yolo11n")
    dossier = Path(modele.trainer.save_dir)
    (ICI / "modele").mkdir(exist_ok=True)
    (ICI / "resultats").mkdir(exist_ok=True)
    shutil.copy(dossier / "weights" / "best.pt", ICI / "modele" / "argan_guard.pt")
    shutil.copy(dossier / "results.csv", ICI / "resultats" / "courbes.csv")
    (ICI / "resultats" / "entrainement.json").write_text(json.dumps({
        "modele": "YOLO11n", "tours": a.tours, "taille": a.taille,
        "materiel": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "processeur",
        "minutes": round((time.time() - debut) / 60, 1)}, indent=2))
    print("Modèle enregistré : detection/modele/argan_guard.pt")


if __name__ == "__main__":
    main()
