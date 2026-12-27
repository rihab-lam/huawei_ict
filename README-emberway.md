# EmberWay (nom provisoire)

Des drones virtuels couvrent un feu simulé. L'IA estime dans combien de minutes chaque route sera coupée, puis le programme classe les zones habitées à évacuer.

**Aide à la décision testée en simulation. Les routes sont fabriquées et les chemins doivent toujours être validés par les secours.**

## Pour la personne 2 (app et carte)

**Sans Python :** les fichiers de `demo_data/` contiennent trois feux déjà calculés (Maroc, Grèce, Californie). Chaque fichier a deux parties :

- `map` : ce qui ne change pas (relief, végétation, zones, routes). La carte fait 128 × 128 cases de 50 m. La ligne 0 est au nord, la colonne 0 à l'ouest.
- `states` : 61 états, un toutes les 2 minutes simulées.

**En direct :** toute l'app passe par une seule classe.

```python
from engine.service import Simulation

s = Simulation("gr_evia", row=70, col=50, wind_ms=10, wind_toward_deg=60, drone_count=4)
carte = s.map()          # à dessiner une fois
s.advance(minutes=2)
etat = s.state()         # à redessiner à chaque pas
s.set_wind(14, 180)      # 0 = vers le nord, 90 = vers l'est
```

| Champ de `state()` | Contenu |
|---|---|
| `burning`, `burnt` | cases `[ligne, colonne]` en feu ou déjà brûlées |
| `drones` | position de chaque drone |
| `fire_surface_seen_pct` | part de la surface brûlée ou en feu déjà vue par les drones |
| `routes` | minutes avant coupure : `cut_early_min` (prudent), `cut_middle_min`, `cut_late_min` ; 180 veut dire « 180 ou plus » |
| `priorities` | zones classées, la plus urgente d'abord : `zone`, `route` proposée, `margin_min` |
| `no_route_in_time` | `true` : aucune route ne laisse assez de temps : afficher une alerte rouge et ne pas dessiner la route comme proposée |
| `beyond_horizon` | `true` : la marge est « au moins » cette valeur |

Les routes et priorités restent vides tant qu'aucun drone n'a vu le feu (10 premières minutes). `Simulation` signale une erreur `ValueError` si on clique sur de l'eau, de la roche ou hors de la carte.

## Installer

Il faut Python 3.11 ou 3.12 (MindSpore ne s'installe pas sur Python 3.13).

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python -m pytest tests
```

## Refaire les résultats

```
python scripts/fetch_sites.py       # télécharge les cartes (déjà fournies)
python scripts/make_dataset.py      # simule les feux, 5 min sur 4 cœurs
python scripts/train.py             # entraîne le modèle, 3 min
python scripts/evaluate.py          # chiffres du modèle
python scripts/measure_drones.py    # chiffres des drones
python scripts/chance_floor.py      # part du hasard dans l'erreur
python scripts/export_demo.py       # refait demo_data
python scripts/figures.py           # refait les images (matplotlib et ffmpeg)
```

Tous les réglages sont dans `engine/config.py`.

## Données

ESA WorldCover 2021 v200 (CC BY 4.0, © ESA WorldCover project / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium) et Copernicus DEM GLO-30.
