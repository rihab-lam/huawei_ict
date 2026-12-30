"""Copie dans chiffres.txt les chiffres à citer, lus dans les fichiers de résultats."""
import json
from pathlib import Path

R = Path(__file__).resolve().parents[1]
lire = lambda f: json.loads((R / f).read_text(encoding="utf-8"))
m, d, h, j = (lire(f"results/{n}.json") for n in ("metrics", "drones", "chance_floor", "dataset"))
v, rep, ent = (lire(f"detection/resultats/{n}.json") for n in ("mesures", "repartition", "entrainement"))
z, r, i, t = (m["decisions"]["first_zone_correct_pct"], m["decisions"]["road_open_long_enough_pct"],
              v["par_image"], m["cut_within_60_min"])
feu, rien = i["feu_ou_fumee_signale"] + i["feu_ou_fumee_manque"], i["fausse_alerte"] + i["rien_et_silence"]
texte = f"""FIRESIGHT : CHIFFRES À CITER (fichier créé par scripts/chiffres.py)

DÉTECTION, sur de vraies photos (detection/resultats)
- Images D-Fire : {sum(x['images'] for x in rep.values())} ({rep['apprentissage']['images']} apprentissage, {rep['ajustement']['images']} ajustement, {rep['test']['images']} test)
- Entraînement : {ent['modele']}, {ent['tours']} tours, {ent['taille']} pixels, {ent['minutes']} minutes, {ent['materiel']}
- Précision {v['precision']}, rappel {v['rappel']}, mAP50 {v['mAP50']}, mAP50-95 {v['mAP50_95']}
- {i['feu_ou_fumee_signale']} images signalées sur {feu} avec feu ou fumée ; {i['feu_ou_fumee_manque']} manquées
- {i['fausse_alerte']} fausses alertes sur {rien} images sans feu ni fumée

PRÉVISION ET ÉVACUATION, sur des feux SIMULÉS (results/metrics.json)
- Apprentissage : {j['train']['fires']} feux dans {j['train']['places']} lieux. Test : {j['test']['fires']} feux dans {j['test']['places']} lieux jamais vus
- Première zone à évacuer bien choisie : {z['EmberWay']} % des {m['decisions']['first_zone_cases']} cas
  Formule relief + vent : {z['relief + wind formula']} %. Zone la plus proche du feu : {z['closest fire']} %
- Route choisie ouverte assez longtemps : {r['EmberWay']} % des {m['decisions']['road_cases']} cas
  Formule relief + vent : {r['relief + wind formula']} %. Route la plus courte : {r['shortest open road']} %
- Erreur sur les minutes avant coupure : {m['error_min']['EmberWay']} min. Formule : {m['error_min']['relief + wind formula']} min
  Le hasard du feu empêche de descendre sous {h['error_with_perfect_information_min']} min environ
- Coupures dans l'heure annoncées : {t['warned_pct']} %. Alertes justes : {t['warnings_correct_pct']} %

DRONES VIRTUELS (results/drones.json, {d['fires']} feux simulés, minutes {d['from_minute']} à {d['to_minute']})
- Surface du feu vue avec 3 drones (comme dans l'app en direct) : {d['sharing']['3']['fire_surface_seen_pct']} %
- Avec 4 drones (comme dans les scénarios enregistrés) : {d['sharing']['4']['fire_surface_seen_pct']} %

À TOUJOURS DIRE
- Le feu, les drones, leurs positions et les routes sont simulés. Le relief et la végétation sont réels.
- L'IA de prévision fait presque comme la formule sur les minutes. Son avantage est le choix de la première zone.
"""
(R / "chiffres.txt").write_text(texte, encoding="utf-8")
print(texte)
