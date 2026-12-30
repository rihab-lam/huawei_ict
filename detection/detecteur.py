"""La fonction à utiliser dans l'app : une image entre, des zones sortent.

    from detection.detecteur import detecter
    zones = detecter(image)
    # [{"classe": "fumee", "confiance": 0.81, "boite": [x1, y1, x2, y2]}, ...]

Les boîtes sont en pixels. Une liste vide veut dire « rien vu », pas « aucun feu ».
"""
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageOps

MODELE = Path(__file__).resolve().parent / "modele" / "argan_guard.pt"


class ModeleAbsent(RuntimeError):
    pass


@lru_cache(maxsize=1)
def _charger(chemin):
    from ultralytics import YOLO
    return YOLO(chemin)


def detecter(image, confiance=0.25, modele=MODELE):
    """image : chemin, fichier ouvert ou image PIL."""
    if not Path(modele).exists():
        raise ModeleAbsent("Aucun modèle entraîné : lancez detection/entrainer.py")
    if not isinstance(image, Image.Image):
        image = Image.open(image)
    image = ImageOps.exif_transpose(image).convert("RGB")
    reponse = _charger(str(modele)).predict(image, conf=confiance, verbose=False)[0]
    zones = [{"classe": reponse.names[int(c)], "confiance": round(float(s), 3),
              "boite": [round(float(v)) for v in b]}
             for c, s, b in zip(reponse.boxes.cls, reponse.boxes.conf, reponse.boxes.xyxy)]
    return sorted(zones, key=lambda z: -z["confiance"])
