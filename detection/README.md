# Détection

Responsable : personne 1. Le modèle YOLO11n encadre la fumée et le feu sur une image. Il peut se tromper : une personne confirme toujours.

## Images

[D-Fire](https://github.com/gaia-solutions-on-demand/DFireDataset), plus de 21 000 images annotées. Licence **CC0 1.0** pour la collection. Quelques images viennent d'autres jeux publics (HPWREN, FESB, FireNet), qu'il faut citer. Article à citer : de Venâncio, Lisboa et Barbosa, *Neural Computing and Applications*, 2022.

Les images ne sont pas dans le dépôt. Le script crée trois groupes dans `detection/images/` :

| Groupe | Part | Usage |
|---|---|---|
| `apprentissage` | 70 % | le modèle apprend dessus |
| `ajustement` | 15 % | choisit la meilleure version |
| `test` | 15 % | jamais vu avant les mesures |

## Résultats du premier entraînement

2 000 images, 20 tours, 416 pixels, 24 minutes sur un processeur ordinaire. Mesures sur les 300 images de test :

| | Fumée | Feu | Ensemble |
|---|---|---|---|
| Précision | 0,61 | 0,53 | 0,57 |
| Rappel | 0,55 | 0,49 | 0,52 |
| mAP50 | 0,54 | 0,48 | 0,51 |

- Sur 225 images avec feu ou fumée, 169 sont signalées et 56 manquées. Sur 151 des 169, au moins une zone est bien placée.
- Sur 75 images sans feu ni fumée, 11 donnent une fausse alerte : nuages, soleil voilé, phares, lampes, tache ou insecte sur la caméra (`resultats/fausses_alertes.jpg`).

C'est un modèle de démonstration. Plus d'images, 640 pixels et 50 tours sur un GPU devraient l'améliorer. Il faut alors refaire ce tableau.

## Refaire

```
pip install -r detection/requirements.txt
python detection/preparer_donnees.py CHEMIN_DFIRE --nombre 1500
python detection/entrainer.py --tours 50 --taille 640
python detection/evaluer.py --taille 640
```

Avec un GPU gratuit : `entrainement_colab.ipynb`. Sur ModelArts, le même script `entrainer.py` peut servir d'algorithme personnalisé ; cela n'a pas encore été essayé.

## Utiliser

```python
from detection.detecteur import detecter
detecter("photo.jpg")
# [{"classe": "fumee", "confiance": 0.81, "boite": [x1, y1, x2, y2]}]
```

YOLO11 (Ultralytics) est sous licence AGPL-3.0 : le code de l'app doit rester public.
