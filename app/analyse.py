"""Ouvre une photo reçue, la passe au modèle et formule un verdict."""
import io
import warnings

from PIL import Image, ImageOps, UnidentifiedImageError

COTE_MIN = 64                 # en dessous, le modèle n'a rien à analyser
PIXELS_MAX = 50_000_000       # protège la mémoire du serveur
SEUIL_BAS = 0.05


class ImageRefusee(ValueError):
    """Le message est écrit pour l'opérateur."""


def ouvrir(contenu):
    if not contenu:
        raise ImageRefusee("Ce fichier est vide.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(contenu))
        largeur, hauteur = image.size
        if largeur * hauteur > PIXELS_MAX:
            raise ImageRefusee(f"Photo trop grande ({largeur} × {hauteur} pixels). Réduisez-la avant de l'importer.")
        if min(largeur, hauteur) < COTE_MIN:
            raise ImageRefusee(f"Photo trop petite ({largeur} × {hauteur} pixels). Il faut au moins "
                               f"{COTE_MIN} pixels de côté.")
        return ImageOps.exif_transpose(image).convert("RGB")
    except ImageRefusee:
        raise
    except Image.DecompressionBombError:
        raise ImageRefusee("Photo trop grande. Réduisez-la avant de l'importer.") from None
    except UnidentifiedImageError:
        raise ImageRefusee("Ce fichier n'est pas une photo JPG ou PNG lisible.") from None
    except Exception:
        raise ImageRefusee("Cette photo est abîmée ou incomplète. Importez-la de nouveau.") from None


def analyser(contenu):
    """Toutes les zones au-dessus du seuil le plus bas : le curseur filtre ensuite sans recalcul."""
    from detection.detecteur import detecter
    return detecter(ouvrir(contenu), SEUIL_BAS)


def verdict(zones):
    """(niveau, titre, explication) pour les zones gardées par le seuil."""
    meilleur = {c: max((z["confiance"] for z in zones if z["classe"] == c), default=0) for c in ("feu", "fumee")}
    if meilleur["feu"] and meilleur["fumee"]:
        titre = "ALERTE : flammes et fumée signalées"
    elif meilleur["feu"]:
        titre = "ALERTE : flammes signalées"
    elif meilleur["fumee"]:
        titre = "ALERTE : fumée signalée"
    else:
        return "rien", "Rien de signalé", "Le modèle peut manquer un feu : regardez la photo vous-même."
    return "alerte", titre, "Le modèle peut se tromper (nuages, soleil, lampes). Vérifiez la photo avant de confirmer."
