"""Collecte des données chiffrées officielles (gratuites, sans clé).

Usage :
    python scripts/donnees.py bce           # télécharge les taux de référence BCE (90 jours)
    python scripts/donnees.py performance   # le samedi : performance de la semaine -> performance.csv
    python scripts/donnees.py bilan         # biais contre résultats, et contre une référence naïve
    python scripts/donnees.py cftc          # positionnement CFTC -> positionnement.csv

Chaque commande affiche un résumé JSON sur la dernière ligne. En cas d'échec, elle s'arrête
avec un message clair et un code non nul : ne jamais inventer les chiffres manquants.
"""
import csv
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import DEVISES, biais_depuis_etat, chemin, ecrire_json, erreur, lire_json  # noqa: E402

UA = "biais-fx-bot/2.0 (usage personnel; github.com/elie08am-sudo/biais-fx)"
URL_BCE = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml"
URL_CFTC_API = "https://publicreporting.cftc.gov/resource/gpe5-46if.json"
URL_CFTC_TEXTE = "https://www.cftc.gov/dea/futures/financial_lf.htm"
# Codes officiels des contrats CFTC (Traders in Financial Futures).
CODES_CFTC = {
    "EUR": "099741", "JPY": "097741", "GBP": "096742", "CHF": "092741",
    "CAD": "090741", "AUD": "232741", "NZD": "112741", "USD": "098662",
}


def telecharger(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as rep:
            return rep.read()
    except (urllib.error.URLError, TimeoutError) as e:
        raise RuntimeError(f"téléchargement impossible ({getattr(e, 'code', '')} {getattr(e, 'reason', e)})")


# ---------------------------------------------------------------- BCE

def lire_bce(rafraichir=True):
    """Renvoie {date: {devise: valeur d'une unité en EUR}} avec EUR = 1."""
    fichier = chemin("donnees", "bce_90j.xml")
    if rafraichir or not os.path.exists(fichier):
        try:
            contenu = telecharger(URL_BCE)
        except RuntimeError as e:
            erreur(f"taux BCE : {e}")
        os.makedirs(os.path.dirname(fichier), exist_ok=True)
        with open(fichier, "wb") as f:
            f.write(contenu)
    racine = ET.parse(fichier).getroot()
    taux = {}
    for noeud in racine.iter():
        if noeud.tag.endswith("Cube") and "time" in noeud.attrib:
            jour = dt.date.fromisoformat(noeud.attrib["time"])
            valeurs = {"EUR": 1.0}
            for enfant in noeud:
                dev = enfant.attrib.get("currency")
                if dev in DEVISES:
                    valeurs[dev] = 1.0 / float(enfant.attrib["rate"])  # valeur d'une unité en EUR
            if all(d in valeurs for d in DEVISES):
                taux[jour] = valeurs
    if not taux:
        erreur("taux BCE : fichier vide ou format inattendu")
    return taux


def variation_croisee(debut, fin):
    """Variation moyenne en % de chaque devise face aux 7 autres entre deux jeux de taux."""
    resultat = {}
    for d in DEVISES:
        variations = []
        for o in DEVISES:
            if o == d:
                continue
            variations.append((fin[d] / fin[o]) / (debut[d] / debut[o]) - 1)
        resultat[d] = round(sum(variations) / len(variations) * 100, 3)
    return resultat


def cmd_bce():
    taux = lire_bce()
    jours = sorted(taux)
    dernier = jours[-1]
    veille = jours[-2] if len(jours) > 1 else None
    resume = {"dernier_fixing": dernier.isoformat(), "nb_jours": len(jours)}
    if veille:
        resume["variation_1_jour_pct"] = variation_croisee(taux[veille], taux[dernier])
    print(json.dumps(resume, ensure_ascii=False))


def cmd_performance():
    taux = lire_bce()
    jours = sorted(taux)
    fin = jours[-1]
    candidats = [j for j in jours if j <= fin - dt.timedelta(days=7)]
    if not candidats:
        erreur("pas assez d'historique BCE pour une semaine")
    debut = candidats[-1]
    var = variation_croisee(taux[debut], taux[fin])
    annee, sem, _ = fin.isocalendar()
    semaine = f"{annee}-S{sem:02d}"

    etat = lire_json("etat.json", {}) or {}
    biais_debut = etat.get("biais_debut_semaine", {})

    fichier = chemin("performance.csv")
    lignes = []
    if os.path.exists(fichier):
        with open(fichier, encoding="utf-8", newline="") as f:
            lignes = [l for l in csv.DictReader(f) if l.get("semaine") != semaine]
    for d in DEVISES:
        lignes.append({"semaine": semaine, "debut": debut.isoformat(), "fin": fin.isoformat(),
                       "devise": d, "biais_debut": biais_debut.get(d, ""), "variation": var[d]})
    with open(fichier, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["semaine", "debut", "fin", "devise", "biais_debut", "variation"])
        w.writeheader()
        w.writerows(lignes)

    # Les biais actuels deviennent ceux du début de la semaine suivante.
    etat["biais_debut_semaine"] = biais_depuis_etat(etat)
    ecrire_json("etat.json", etat)
    print(json.dumps({"semaine": semaine, "debut": debut.isoformat(), "fin": fin.isoformat(),
                      "lignes": [{"devise": d, "biais_debut": biais_debut.get(d, ""), "variation": var[d]}
                                 for d in DEVISES]}, ensure_ascii=False))


def cmd_bilan():
    """Taux de bonnes directions du bot, comparé à une référence naïve (même sens que la semaine d'avant)."""
    fichier = chemin("performance.csv")
    if not os.path.exists(fichier):
        erreur("performance.csv n'existe pas encore")
    with open(fichier, encoding="utf-8", newline="") as f:
        lignes = list(csv.DictReader(f))
    par_devise = {}
    for l in sorted(lignes, key=lambda x: x["semaine"]):
        par_devise.setdefault(l["devise"], []).append(l)
    bot_ok = bot_n = naif_ok = naif_n = 0
    for suite in par_devise.values():
        precedente = None
        for l in suite:
            v = float(l["variation"])
            if l["biais_debut"] not in ("", None):
                b = int(l["biais_debut"])
                if b != 0 and v != 0:
                    bot_n += 1
                    bot_ok += (b > 0) == (v > 0)
            if precedente is not None and precedente != 0 and v != 0:
                naif_n += 1
                naif_ok += (precedente > 0) == (v > 0)
            precedente = v
    def taux(ok, n):
        return None if n == 0 else round(ok / n * 100, 1)
    print(json.dumps({
        "semaines": len({l["semaine"] for l in lignes}),
        "bot": {"paris_non_neutres": bot_n, "bonne_direction_pct": taux(bot_ok, bot_n)},
        "reference_naive": {"paris": naif_n, "bonne_direction_pct": taux(naif_ok, naif_n)},
        "avertissement": "Sous une vingtaine de semaines, ces pourcentages ne prouvent rien.",
    }, ensure_ascii=False))


# ---------------------------------------------------------------- CFTC

def cftc_api():
    codes = ",".join(f"'{c}'" for c in CODES_CFTC.values())
    params = {
        "$where": f"cftc_contract_market_code in({codes})",
        "$order": "report_date_as_yyyy_mm_dd DESC",
        "$limit": "2000",
        "$select": "cftc_contract_market_code,report_date_as_yyyy_mm_dd,"
                   "lev_money_positions_long,lev_money_positions_short,open_interest_all",
    }
    donnees = json.loads(telecharger(URL_CFTC_API + "?" + urllib.parse.urlencode(params)))
    historique = {}
    code_vers_dev = {v: k for k, v in CODES_CFTC.items()}
    for ligne in donnees:
        dev = code_vers_dev.get(ligne.get("cftc_contract_market_code"))
        if not dev:
            continue
        oi = float(ligne["open_interest_all"])
        if oi <= 0:
            continue
        net = float(ligne["lev_money_positions_long"]) - float(ligne["lev_money_positions_short"])
        historique.setdefault(dev, []).append((ligne["report_date_as_yyyy_mm_dd"][:10], net / oi * 100))
    return historique


def cftc_texte():
    """Secours : rapport officiel de la semaine en texte (positions des leveraged funds)."""
    texte = telecharger(URL_CFTC_TEXTE).decode("latin-1")
    m = re.search(r"Positions as of (\w+ \d+, \d{4})", texte)
    if not m:
        raise RuntimeError("date du rapport CFTC introuvable")
    date = dt.datetime.strptime(m.group(1), "%B %d, %Y").date().isoformat()
    historique = {}
    for dev, code in CODES_CFTC.items():
        pos = texte.find(f"CFTC Code #{code}")
        if pos < 0:
            continue
        bloc = texte[pos:pos + 2500]
        oi = re.search(r"Open Interest is\s+([\d,]+)", bloc)
        p = bloc.find("Positions")
        if not oi or p < 0:
            continue
        nombres = re.findall(r"-?[\d,]+", bloc[p:p + 400].split("\n", 2)[1] if "\n" in bloc[p:p + 400] else "")
        if len(nombres) < 8:
            continue
        valeurs = [float(n.replace(",", "")) for n in nombres]
        net = valeurs[6] - valeurs[7]  # leveraged funds : long, short
        historique[dev] = [(date, net / float(oi.group(1).replace(",", "")) * 100)]
    if not historique:
        raise RuntimeError("aucun contrat lu dans le rapport texte")
    return historique


def cmd_cftc():
    source = "API publicreporting.cftc.gov"
    try:
        historique = cftc_api()
        if not historique:
            raise RuntimeError("réponse vide")
    except (RuntimeError, ValueError, KeyError) as e:
        print(f"API CFTC indisponible ({e}), passage au rapport texte officiel", file=sys.stderr)
        source = "rapport texte cftc.gov"
        try:
            historique = cftc_texte()
        except RuntimeError as e2:
            erreur(f"CFTC : {e2}")

    fichier = chemin("positionnement.csv")
    anciennes = []
    if os.path.exists(fichier):
        with open(fichier, encoding="utf-8", newline="") as f:
            anciennes = list(csv.DictReader(f))
    connues = {(l["date"], l["devise"]): float(l["net_pct_oi"]) for l in anciennes}
    for dev, serie in historique.items():
        for date, pct in serie:
            connues[(date, dev)] = round(pct, 2)
    with open(fichier, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "devise", "net_pct_oi"])
        for (date, dev), pct in sorted(connues.items()):
            w.writerow([date, dev, pct])

    lignes = []
    for dev in DEVISES:
        serie = sorted((d, v) for (d, x), v in connues.items() if x == dev)
        if not serie:
            lignes.append({"devise": dev, "net_pct_oi": None})
            continue
        date, actuel = serie[-1]
        precedent = serie[-2][1] if len(serie) > 1 else None
        limite = (dt.date.fromisoformat(date) - dt.timedelta(days=3 * 365)).isoformat()
        fenetre = [v for d, v in serie if d >= limite]
        centile = None
        if len(fenetre) >= 26:  # au moins six mois d'historique
            centile = round(sum(v <= actuel for v in fenetre) / len(fenetre) * 100)
        lignes.append({"devise": dev, "date": date, "net_pct_oi": actuel,
                       "var_1sem": None if precedent is None else round(actuel - precedent, 2),
                       "centile_3ans": centile})
    dates = [l["date"] for l in lignes if l.get("date")]
    print(json.dumps({"source": source, "date": max(dates) if dates else None, "lignes": lignes},
                     ensure_ascii=False))


if __name__ == "__main__":
    commandes = {"bce": cmd_bce, "performance": cmd_performance, "bilan": cmd_bilan, "cftc": cmd_cftc}
    if len(sys.argv) != 2 or sys.argv[1] not in commandes:
        erreur("usage : python scripts/donnees.py [bce|performance|bilan|cftc]")
    commandes[sys.argv[1]]()
