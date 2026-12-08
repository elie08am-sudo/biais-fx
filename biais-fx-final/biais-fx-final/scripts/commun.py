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
PASTILLES = {3: "🟢🟢", 2: "🟢", 1: "🟡", 0: "⚪", -1: "🟠", -2: "🔴", -3: "🔴🔴"}
COULEURS = {
    3: "#188038", 2: "#34a853", 1: "#fbbc04", 0: "#9aa0a6",
    -1: "#fa7b17", -2: "#ea4335", -3: "#a50e0e",
}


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


def score(valeur):
    """Convertit un biais (nombre, nom ou dictionnaire) en score de -3 à +3, ou None."""
    if valeur is None:
        return None
    if isinstance(valeur, dict):
        for cle in ("score", "valeur", "niveau", "biais"):
            if cle in valeur:
                return score(valeur[cle])
        return None
    if isinstance(valeur, (int, float)):
        s = int(round(valeur))
        return s if -3 <= s <= 3 else None
    if isinstance(valeur, str):
        texte = valeur.strip()
        if texte.lstrip("+-").isdigit():
            return score(int(texte))
        return SCORE_PAR_NOM.get(texte.lower())
    return None


def biais_depuis_etat(etat):
    """Lit les biais d'etat.json quel que soit l'ancien format utilisé."""
    if not etat:
        return {}
    bloc = etat.get("biais", etat)
    resultat = {}
    for dev in DEVISES:
        s = score(bloc.get(dev)) if isinstance(bloc, dict) else None
        if s is not None:
            resultat[dev] = s
    return resultat
