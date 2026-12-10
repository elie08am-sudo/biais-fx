"""Collecte des données chiffrées officielles (gratuites, sans clé).

Usage :
    python scripts/donnees.py bce           # télécharge les taux de référence BCE (90 jours)
    python scripts/donnees.py performance   # le samedi : performance de la semaine -> performance.csv
    python scripts/donnees.py bilan         # biais contre résultats, et contre une référence naïve
    python scripts/donnees.py cftc          # positionnement CFTC -> positionnement.csv
    python scripts/donnees.py moteurs       # quel moteur de marché domine chaque devise en ce moment
    python scripts/donnees.py surprises     # tendance des surprises de données sur 30 et 90 jours
    python scripts/donnees.py calendrier    # calendrier Forex Factory (cette semaine et la suivante)
    python scripts/donnees.py revue         # le samedi : les points forts et moyens ont-ils eu raison ?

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


# ---------------------------------------------------------------- surprises

def cmd_surprises():
    """Solde des surprises par devise (plus fortes moins plus faibles), sur 30 et 90 jours.

    Version simple, non pondérée, d'un indice de surprises : chaque donnée compte pour 1,
    quelle que soit son importance. Sert au contexte de fond (tendance), pas à un signal.
    """
    fichier = chemin("surprises.csv")
    if not os.path.exists(fichier):
        erreur("surprises.csv n'existe pas encore")
    aujourd_hui = dt.date.today()
    res = {d: {"30j": {"plus_fortes": 0, "conformes": 0, "plus_faibles": 0},
               "90j": {"plus_fortes": 0, "conformes": 0, "plus_faibles": 0}} for d in DEVISES}
    with open(fichier, encoding="utf-8", newline="") as f:
        for l in csv.DictReader(f):
            try:
                jour = dt.date.fromisoformat(l["date"][:10])
            except (KeyError, ValueError):
                continue
            dev, sens = l.get("devise"), (l.get("sens") or "").strip().lower()
            if dev not in res:
                continue
            cle = {"plus forte": "plus_fortes", "plus faible": "plus_faibles", "conforme": "conformes"}.get(sens)
            if not cle:
                continue
            age = (aujourd_hui - jour).days
            for fenetre, jours_max in (("30j", 30), ("90j", 90)):
                if 0 <= age <= jours_max:
                    res[dev][fenetre][cle] += 1
    for d in DEVISES:
        for fen in ("30j", "90j"):
            b = res[d][fen]
            b["solde"] = b["plus_fortes"] - b["plus_faibles"]
    print(json.dumps({"date": aujourd_hui.isoformat(), "devises": res}, ensure_ascii=False))


# ---------------------------------------------------------------- moteurs

# Séries quotidiennes gratuites de la Fed de Saint-Louis (FRED), sans clé.
MOTEURS_FRED = {
    "taux US 2 ans": "DGS2",          # attentes de politique monétaire américaine
    "Bourse US (S&P 500)": "SP500",   # appétit pour le risque
    "peur (VIX)": "VIXCLS",           # aversion au risque
    "pétrole (WTI)": "DCOILWTICO",    # matières premières énergie
}
URL_FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"


def lire_fred(code):
    texte = telecharger(URL_FRED.format(code)).decode("utf-8")
    serie = {}
    for ligne in texte.strip().splitlines()[1:]:
        morceaux = ligne.split(",")
        if len(morceaux) != 2 or morceaux[1] in (".", ""):
            continue
        try:
            serie[dt.date.fromisoformat(morceaux[0])] = float(morceaux[1])
        except ValueError:
            continue
    if not serie:
        raise RuntimeError(f"série FRED {code} vide")
    return serie


def correlation(x, y):
    n = len(x)
    if n < 10:
        return None
    mx, my = sum(x) / n, sum(y) / n
    cov = sum((a - mx) * (b - my) for a, b in zip(x, y))
    vx = sum((a - mx) ** 2 for a in x)
    vy = sum((b - my) ** 2 for b in y)
    if vx == 0 or vy == 0:
        return None
    return cov / (vx * vy) ** 0.5


def cmd_moteurs():
    """Corrélation glissante entre chaque devise (face aux 7 autres) et quelques moteurs de marché.

    Variations sur 2 jours ouvrés, pour atténuer le décalage d'heure entre le fixing BCE (vers 14 h 10)
    et la clôture américaine. Fenêtre longue de 60 jours, fenêtre courte de 20 jours pour voir si le
    moteur dominant est en train de changer. Une corrélation n'est pas une cause : c'est un indice
    de ce que le marché regarde en ce moment, à croiser avec les faits.
    """
    taux = lire_bce()
    jours = sorted(taux)
    series = {}
    echecs = []
    for nom, code in MOTEURS_FRED.items():
        try:
            series[nom] = lire_fred(code)
        except RuntimeError as e:
            echecs.append(f"{nom} : {e}")
    if not series:
        erreur("aucune série de moteurs disponible (FRED inaccessible ?)")

    def derniere_valeur(serie, jour):
        for k in range(0, 6):
            j = jour - dt.timedelta(days=k)
            if j in serie:
                return serie[j]
        return None

    pas = 2
    points = []  # (jour, perf devises, variations moteurs)
    for i in range(pas, len(jours)):
        d0, d1 = jours[i - pas], jours[i]
        perf = variation_croisee(taux[d0], taux[d1])
        var = {}
        for nom, serie in series.items():
            a, b = derniere_valeur(serie, d0), derniere_valeur(serie, d1)
            if a is None or b is None:
                continue
            var[nom] = (b - a) if nom == "taux US 2 ans" else (b / a - 1) * 100
        points.append((d1, perf, var))

    resultat = {"date": jours[-1].isoformat(), "fenetres_jours": [60, 20], "devises": {}, "echecs": echecs}
    for dev in DEVISES:
        lignes = []
        for nom in series:
            for fenetre in (60, 20):
                sous = [(p[1][dev], p[2][nom]) for p in points[-fenetre:] if nom in p[2]]
                r = correlation([a for a, _ in sous], [b for _, b in sous])
                if fenetre == 60:
                    ligne = {"moteur": nom, "r_60j": None if r is None else round(r, 2)}
                else:
                    ligne["r_20j"] = None if r is None else round(r, 2)
            lignes.append(ligne)
        lignes.sort(key=lambda l: -abs(l["r_60j"] or 0))
        top = lignes[0] if lignes else None
        if top and top["r_60j"] is not None and abs(top["r_60j"]) >= 0.4:
            force = "fort" if abs(top["r_60j"]) >= 0.6 else "moyen"
            dominant = {"moteur": top["moteur"], "lien": force,
                        "sens": "même sens" if top["r_60j"] > 0 else "sens inverse"}
        else:
            dominant = {"moteur": None, "lien": "faible",
                        "sens": "aucun moteur de marché ne domine : regarder les thèmes propres à la devise"}
        recent = max(lignes, key=lambda l: abs(l.get("r_20j") or 0)) if lignes else None
        changement = None
        if recent and top and recent["moteur"] != top["moteur"] and abs(recent.get("r_20j") or 0) >= 0.5 \
                and abs(recent.get("r_20j") or 0) > abs(top["r_60j"] or 0) + 0.15:
            changement = f"sur 20 jours, {recent['moteur']} prend le dessus (r = {recent['r_20j']})"
        resultat["devises"][dev] = {"dominant": dominant, "changement": changement, "detail": lignes}
    print(json.dumps(resultat, ensure_ascii=False))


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


# ---------------------------------------------------------------- calendrier Forex Factory

URLS_FF = ["https://nfs.faireconomy.media/ff_calendar_thisweek.json",
           "https://nfs.faireconomy.media/ff_calendar_nextweek.json"]


def cmd_calendrier():
    """Rendez-vous d'importance moyenne ou forte, à l'heure de Paris, avec consensus et précédent.

    Le flux public de Forex Factory ne donne pas le chiffre publié : celui-ci vient de la presse.
    Le flux est mis à jour quelques fois par jour : ne pas le télécharger plus de deux fois par passage."""
    try:
        from zoneinfo import ZoneInfo
        paris = ZoneInfo("Europe/Paris")
    except Exception:
        paris = dt.timezone(dt.timedelta(hours=1))
    evenements, erreurs = [], []
    for url in URLS_FF:
        try:
            donnees = json.loads(telecharger(url).decode("utf-8"))
        except (RuntimeError, ValueError) as e:
            erreurs.append(f"{url.rsplit('/', 1)[-1]} : {e}")
            continue
        for ev in donnees:
            if ev.get("impact") not in ("High", "Medium") or ev.get("country") not in DEVISES:
                continue
            try:
                quand = dt.datetime.fromisoformat(ev["date"]).astimezone(paris)
            except (KeyError, ValueError):
                continue
            evenements.append({"quand": quand.strftime("%Y-%m-%d %H:%M"), "devise": ev["country"],
                               "titre": ev.get("title", ""), "importance": "forte" if ev["impact"] == "High" else "moyenne",
                               "consensus": ev.get("forecast", ""), "precedent": ev.get("previous", "")})
    if not evenements:
        erreur("calendrier Forex Factory indisponible : " + " ; ".join(erreurs))
    evenements.sort(key=lambda e: e["quand"])
    os.makedirs(chemin("donnees"), exist_ok=True)
    ecrire_json(os.path.join("donnees", "calendrier.json"), evenements)
    print(json.dumps({"source": "Forex Factory (flux public)", "nombre": len(evenements),
                      "erreurs": erreurs, "evenements": evenements}, ensure_ascii=False))


# ---------------------------------------------------------------- revue des points

def cmd_revue():
    """Pour chaque point fort ou moyen dont la date (« quand ») est passée depuis 3 à 12 jours :
    la devise a-t-elle bougé dans le sens du point, face aux 7 autres, entre la veille et deux
    jours de bourse après ? Sert à écrire lecons.md. Une seule observation ne prouve rien : c'est
    la répétition des erreurs sur un même type de point qui compte."""
    taux = lire_bce()
    jours = sorted(taux)
    aujourd_hui = dt.date.today()
    try:
        with open(chemin("arguments.csv"), newline="", encoding="utf-8") as f:
            lignes = list(csv.DictReader(f))
    except FileNotFoundError:
        erreur("arguments.csv absent : rien à revoir")
    points = {}
    for l in lignes:
        if l.get("categorie") not in ("haussier", "baissier") or (l.get("poids") or "").lower() not in ("fort", "moyen"):
            continue
        try:
            q = dt.date.fromisoformat((l.get("quand") or "")[:10])
        except ValueError:
            continue
        if not 3 <= (aujourd_hui - q).days <= 12:
            continue
        points[(l["devise"], l.get("point", ""), q)] = l  # la dernière version du point
    resultats = []
    for (dev, point, q), l in sorted(points.items(), key=lambda x: x[0][2]):
        avant = [j for j in jours if j < q]
        apres = [j for j in jours if j >= q]
        if not avant or len(apres) < 3:
            resultats.append({"devise": dev, "point": point, "quand": q.isoformat(), "verdict": "trop tôt"})
            continue
        var = variation_croisee(taux[avant[-1]], taux[apres[2]])[dev]
        sens = 1 if l["categorie"] == "haussier" else -1
        if abs(var) < 0.15:
            verdict = "pas de mouvement net"
        else:
            verdict = "dans le sens du point" if var * sens > 0 else "contre le point"
        resultats.append({"devise": dev, "point": point, "type": l.get("type"), "poids": l.get("poids"),
                          "categorie": l["categorie"], "quand": q.isoformat(),
                          "du": avant[-1].isoformat(), "au": apres[2].isoformat(),
                          "variation_pct": var, "verdict": verdict})
    bilan = {}
    for r in resultats:
        if r.get("type"):
            b = bilan.setdefault(r["type"], {"dans le sens du point": 0, "contre le point": 0, "pas de mouvement net": 0})
            b[r["verdict"]] += 1
    print(json.dumps({"points": resultats, "par_type": bilan}, ensure_ascii=False))


if __name__ == "__main__":
    commandes = {"bce": cmd_bce, "performance": cmd_performance, "bilan": cmd_bilan, "cftc": cmd_cftc,
                 "moteurs": cmd_moteurs, "surprises": cmd_surprises, "calendrier": cmd_calendrier, "revue": cmd_revue}
    if len(sys.argv) != 2 or sys.argv[1] not in commandes:
        erreur("usage : python scripts/donnees.py [bce|performance|bilan|cftc|moteurs|surprises|calendrier|revue]")
    commandes[sys.argv[1]]()
