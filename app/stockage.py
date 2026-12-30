"""Enregistre les images envoyées dans un bucket OBS (Huawei Cloud).

Il faut quatre variables d'environnement : OBS_AK, OBS_SK, OBS_ENDPOINT et
OBS_BUCKET. Sans elles, l'image n'est enregistrée nulle part. Ne mettez jamais
ces clés dans GitHub.
"""
import os
import uuid
from datetime import datetime, timezone

VARIABLES = ("OBS_AK", "OBS_SK", "OBS_ENDPOINT", "OBS_BUCKET")


def actif():
    return all(os.environ.get(v) for v in VARIABLES)


def enregistrer(contenu, extension):
    """Envoie les octets de l'image et renvoie son nom dans le bucket."""
    from obs import ObsClient
    nom = f"images/{datetime.now(timezone.utc):%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:8]}.{extension}"
    client = ObsClient(access_key_id=os.environ["OBS_AK"], secret_access_key=os.environ["OBS_SK"],
                       server=os.environ["OBS_ENDPOINT"])
    try:
        reponse = client.putContent(os.environ["OBS_BUCKET"], nom, contenu)
    finally:
        client.close()
    if reponse.status >= 300:
        raise RuntimeError(f"OBS a refusé l'image : {reponse.status} {reponse.errorCode}")
    return nom
