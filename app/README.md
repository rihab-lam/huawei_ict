# Application FireSight

```
streamlit run app/app.py
```

L'app s'ouvre sur http://localhost:7860.

| Fichier | Rôle |
|---|---|
| `app.py` | les deux pages : Détection, puis Simulation et évacuation |
| `carte.py` | dessine le feu, les drones, les zones et les routes sur la vraie carte |
| `scenarios.py` | lit les scénarios enregistrés ou lance le moteur en direct |
| `stockage.py` | envoie les photos dans OBS, seulement si les quatre variables `OBS_...` existent |
| `test_app.py` | tests : `python -m pytest app` |

Le feu confirmé démarre à la position simulée du drone choisi. Le calcul en direct a besoin de MindSpore ; les trois scénarios enregistrés fonctionnent sans lui.
