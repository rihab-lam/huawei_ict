# FireSight

Application web d'aide à la décision contre les feux de forêt. Équipe Vortex, Huawei ICT Competition 2026-2027, piste Innovation. Encadrant : Pr Brahim Ait Skourt.

1. Un drone simulé envoie une photo. Un modèle YOLO11n y cherche de la fumée et des flammes.
2. Une personne confirme le départ de feu.
3. Le feu est simulé sur le vrai relief et la vraie végétation du lieu, selon le vent.
4. Un réseau MindSpore estime dans combien de minutes chaque route sera coupée.
5. L'app classe les zones à évacuer et dessine en bleu les chemins proposés.

**Ce qui est simulé : les drones, leurs positions, le feu et les routes. Une personne valide chaque décision. Ce n'est pas un système prêt pour le terrain.**

## Installer (Windows)

Il faut Python 3.11 ou 3.12.

```
py -3.12 -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
venv\Scripts\python.exe -m pytest tests app
venv\Scripts\python.exe -m streamlit run app/app.py
```

Ensuite, un double-clic sur `Lancer FireSight.bat` suffit pour ouvrir l'app.

## Résultats

Tous les chiffres sont dans [chiffres.txt](chiffres.txt), créé par `scripts/chiffres.py` à partir des fichiers de résultats.

- Première zone à évacuer bien choisie dans 87,8 % des 674 cas simulés, contre 68,5 % avec une formule de relief et de vent.
- Fumée ou flammes signalées sur 169 photos de test sur 225. 11 fausses alertes sur 75 photos sans feu.

## Dossiers

| Dossier | Contenu |
|---|---|
| `app/` | application Streamlit |
| `detection/` | modèle YOLO11n, entraînement et mesures ([détails](detection/README.md)) |
| `engine/`, `scripts/`, `results/` | feu, drones, modèle MindSpore et mesures ([détails](README-emberway.md)) |
| `data/`, `demo_data/` | cartes des 32 lieux et trois scénarios enregistrés |
| `livrables/` | guide Huawei Cloud, formulaire, plan des documents, script vidéo |

## Limites

- Les routes sont fabriquées par le programme. Elles ne suivent pas les vraies routes.
- Le modèle de feu n'a pas été réglé sur de vrais incendies.
- La détection manque des feux et donne de fausses alertes.
- Une photo importée ne contient pas de position : c'est l'opérateur qui choisit le drone.

## Sources et licences

- Photos : [D-Fire](https://github.com/gaia-solutions-on-demand/DFireDataset), collection sous CC0 1.0. Les auteurs n'ont pas les droits sur les images elles-mêmes ; celles de HPWREN, FESB et FireNet gardent leurs conditions. De Venâncio, Lisboa et Barbosa, *Neural Computing and Applications*, 2022.
- Végétation : ESA WorldCover 2021 v200, CC BY 4.0, © ESA WorldCover project, contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium.
- Relief : Copernicus DEM GLO-30. Fonds de carte : © OpenStreetMap contributors, Esri World Imagery.
- YOLO11 (Ultralytics) est sous licence AGPL-3.0 : le code de cette application doit rester public.
