"""Outils partagés par les scripts du bot de biais FX.

Uniquement la bibliothèque standard de Python : aucune installation n'est nécessaire.
"""
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEVISES = ["USD", "EUR", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD"]

NIVEAUX = {
    3: "Fortement haussier",
    2: "Haussier",
    1: "Faiblement haussier",
    0: "Neutre",
    -1: "Faiblement baissier",
    -2: "Baissier",
    -3: "Fortement baissier",
}
SCORE_PAR_NOM = {nom.lower(): score for score, nom in NIVEAUX.items()}


def chemin(*morceaux):
    return os.path.join(RACINE, *morceaux)


def erreur(message, code=1):
    """Affiche une erreur claire et arrête le script avec un code non nul."""
    print(f"ERREUR : {message}", file=sys.stderr)
    sys.exit(code)


def lire_json(nom, defaut=None):
    p = chemin(nom)
    if not os.path.exists(p):
        return defaut
    with open(p, encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError as e:
            erreur(f"{nom} est illisible ({e}). Reconstruis-le avant de relancer.")


def ecrire_json(nom, donnees):
    """Écriture atomique : le fichier n'est jamais laissé à moitié écrit."""
    p = chemin(nom)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(p), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, p)
