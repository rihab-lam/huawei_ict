# Plan du Word et du PowerPoint

Tous les chiffres viennent de `chiffres.txt`. Les documents doivent être en anglais, comme le formulaire.

## Word

1. **Problem and value** : la zone la plus proche n'est pas toujours la plus urgente.
2. **Solution overview** : schéma photo → détection → confirmation → simulation → prévision → évacuation. Capture de l'app.
3. **Branch 1: detection** : D-Fire, YOLO11n, entraînement, résultats, `exemples_selection.jpg`, `fausses_alertes.jpg`.
4. **Branch 2: simulation and forecast (EmberWay engine)** : cartes réelles, feu, drones, réseau MindSpore, `first_zone.png`, `road.png`, `drones.png`.
5. **Web application** : captures des deux pages, rôle de l'opérateur.
6. **Huawei technologies** : MindSpore (utilisé). ECS et OBS seulement après le déploiement, avec les captures. ModelArts et CodeArts Agent seulement s'ils sont utilisés.
7. **Limits and next steps** : routes à remplacer par les vraies, feu non réglé sur de vrais incendies, détection à améliorer, vrais drones.
8. **Sources and licences** : reprendre la fin du README.

## PowerPoint, 10 diapositives

| N° | Titre | Visuel |
|---|---|---|
| 1 | FireSight, team Vortex | capture satellite |
| 2 | The closest village is not always the most urgent | carte minute 60 |
| 3 | From a photo to an evacuation order | schéma |
| 4 | 169 of 225 fire photos are signalled | exemples de détection |
| 5 | The fire follows wind, relief and vegetation | captures à 20, 60 et 120 minutes |
| 6 | MindSpore estimates when each road is cut | schéma 15 valeurs → 3 estimations |
| 7 | The right first zone in 87.8% of simulated cases | `first_zone.png` |
| 8 | Live demo | vidéo |
| 9 | Built with Huawei technologies | captures, selon ce qui est fait |
| 10 | Limits and next steps | trois limites, trois suites |

## À corriger dans les anciens documents

- « Argan Guard » devient « FireSight ».
- « 30 × 30 cells near Ifrane » devient « 128 × 128 cells of 50 m, 32 real areas ».
- La planche `exemples.jpg` contient des logos de médias, et un logo y est pris pour du feu : utilisez `exemples_selection.jpg` et écrivez « selected examples ».
- « We will use » : gardez seulement ce qui a été fait.
