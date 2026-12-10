"""Le prix est-il là où ses moteurs disent qu'il devrait être ? (juste valeur de court terme)

Usage :
    python scripts/valeur.py            # calcule, enregistre valeur.csv, affiche un résumé JSON
    python scripts/valeur.py --sources  # teste seulement chaque source de taux à 2 ans

Méthode : celle des modèles de « juste valeur de court terme » des banques (ING, par exemple :
régression glissante du cours sur l'écart de taux à 2 ans, le sentiment de risque et, pour les
devises de matières premières, le prix des matières premières). Ici, pour chaque devise face au
dollar, sur les 120 derniers jours de bourse :

    ln(cours en dollars) = a + b × écart de taux 2 ans + c × ln(VIX) [+ d × ln(pétrole) pour le CAD]

L'écart entre le cours du jour et la valeur du modèle, divisé par l'écart-type des écarts de la
fenêtre, donne un score z. Au-delà de ±1,5 : écart notable (seuil utilisé par ING pour ses modèles
de valorisation). Si le modèle explique mal le cours (R² < 0,4), le résultat est marqué « peu fiable ».

Ce n'est pas une prévision : un écart peut durer, et se fermer par un mouvement des moteurs plutôt
que du prix. Uniquement la bibliothèque standard de Python.
"""
import csv
import datetime as dt
import io
import json
import math
import os
import sys
import urllib.error
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import chemin, ecrire_json, erreur, lire_json  # noqa: E402

UA = "biais-fx-bot/2.0 (usage personnel; github.com/elie08am-sudo/biais-fx)"
FENETRE = 120          # jours de bourse (environ six mois) : convention personnelle
SEUIL_Z = 1.5          # écart notable (seuil des modèles de valorisation d'ING)
R2_MIN = 0.4           # en dessous, le modèle explique trop mal le cours pour être utilisé
URL_BCE_HIST = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"
URL_FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"
PAIRES = {"EUR": "EUR/USD", "GBP": "GBP/USD", "AUD": "AUD/USD", "NZD": "NZD/USD",
          "JPY": "USD/JPY", "CHF": "USD/CHF", "CAD": "USD/CAD"}

# Sources officielles et gratuites du taux souverain à 2 ans. Le fichier sources_taux2a.json, à la
# racine du dépôt, peut remplacer une entrée (par exemple si une adresse change) sans toucher au code.
SOURCES = {
    "USD": {"urls": [URL_FRED.format("DGS2")], "date": 0, "valeur": 1, "maturite": 2,
            "nom": "Trésor américain via FRED"},
    "EUR": {"urls": ["https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y"
                     "?format=csvdata&startPeriod={debut}"],
            "date": "TIME_PERIOD", "valeur": "OBS_VALUE", "maturite": 2,
            "nom": "BCE, courbe des États de la zone euro notés AAA"},
    "JPY": {"urls": ["https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv",
                     "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv"],
            "date": "Date", "valeur": "2Y", "maturite": 2, "nom": "ministère des Finances du Japon"},
    "CAD": {"urls": ["https://www.bankofcanada.ca/valet/observations/BD.CDN.2YR.DQ.YLD/csv?start_date={debut}"],
            "date": "date", "valeur": "BD.CDN.2YR.DQ.YLD", "maturite": 2, "nom": "Banque du Canada (Valet)"},
    "AUD": {"urls": ["https://www.rba.gov.au/statistics/tables/csv/f2-data.csv"],
            "date": 0, "valeur": "FCMYGBAG2", "maturite": 2, "nom": "RBA, tableau F2"},
    "GBP": {"urls": ["https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes"
                     "&Datefrom={debut_boe}&Dateto=now&SeriesCodes=IUDSNZC&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N"],
            "date": "DATE", "valeur": "IUDSNZC", "maturite": 5,
            "nom": "Banque d'Angleterre, rendement zéro coupon 5 ans (À VÉRIFIER : chercher une série 2 ans)"},
    "CHF": {"urls": ["https://data.snb.ch/api/cube/rendoblid/data/csv/en"],
            "date": "Date", "valeur": "Value", "filtre": {"D0": "2J"}, "maturite": 2,
            "nom": "BNS, rendements des obligations de la Confédération (À VÉRIFIER)"},
    "NZD": {"urls": [], "maturite": 2,
            "nom": "aucune source accessible (le site de la RBNZ refuse le bot)"},
}
FORMATS_DATE = ("%Y-%m-%d", "%Y/%m/%d", "%d-%b-%Y", "%d %b %Y", "%d.%m.%Y", "%d/%m/%Y", "%Y-%m")


def telecharger(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=90) as rep:
            return rep.read()
    except (urllib.error.URLError, TimeoutError) as e:
        raise RuntimeError(f"téléchargement impossible ({getattr(e, 'code', '')} {getattr(e, 'reason', e)})")


def lire_date(x):
    x = x.strip().strip('"')
    for f in FORMATS_DATE:
        try:
            return dt.datetime.strptime(x, f).date()
        except ValueError:
            continue
    return None


def nombre(x):
    try:
        v = float(x.strip().strip('"').replace(",", "."))
    except (ValueError, AttributeError):
        return None
    return v if math.isfinite(v) else None


def lire_csv_serie(texte, col_date, col_valeur, filtre=None):
    """Trouve la ligne d'en-tête (celle qui contient la colonne voulue), puis lit date et valeur.
    Gère les fichiers avec des lignes d'explication avant les données."""
    sep = ";" if texte.count(";") > texte.count(",") else ","
    lignes = list(csv.reader(io.StringIO(texte), delimiter=sep))
    entete, debut = None, 0
    if isinstance(col_valeur, str):
        for i, l in enumerate(lignes):
            if col_valeur in [c.strip().strip('"') for c in l]:
                entete, debut = [c.strip().strip('"') for c in l], i + 1
                break
        if entete is None:
            raise RuntimeError(f"colonne « {col_valeur} » introuvable")
    idx_v = entete.index(col_valeur) if entete else col_valeur
    idx_d = (entete.index(col_date) if isinstance(col_date, str) else col_date) if entete else col_date
    idx_f = {entete.index(k): v for k, v in (filtre or {}).items() if entete and k in entete}
    serie = {}
    for l in lignes[debut:]:
        if len(l) <= max(idx_v, idx_d):
            continue
        if any(len(l) <= i or l[i].strip().strip('"') != v for i, v in idx_f.items()):
            continue
        d, v = lire_date(l[idx_d]), nombre(l[idx_v])
        if d and v is not None:
            serie[d] = v
    if not serie:
        raise RuntimeError("aucune donnée lisible")
    return serie


def sources():
    s = {k: dict(v) for k, v in SOURCES.items()}
    for dev, conf in (lire_json("sources_taux2a.json", {}) or {}).items():
        if dev in s and isinstance(conf, dict):
            s[dev].update(conf)
    return s


def taux_2ans(dev, conf, debut):
    if not conf.get("urls"):
        raise RuntimeError("pas d'adresse")
    serie = {}
    for url in conf["urls"]:
        url = url.format(debut=debut.isoformat(), debut_boe=debut.strftime("%d/%b/%Y"))
        texte = telecharger(url).decode("utf-8", errors="replace")
        serie.update(lire_csv_serie(texte, conf.get("date", 0), conf.get("valeur", 1), conf.get("filtre")))
    return {d: v for d, v in serie.items() if d >= debut}


def fred(code, debut):
    texte = telecharger(URL_FRED.format(code)).decode("utf-8")
    return {d: v for d, v in lire_csv_serie(texte, 0, 1).items() if d >= debut}


def bce_historique(debut):
    """{date: {devise: dollars pour une unité}} depuis le fichier complet de la BCE."""
    brut = telecharger(URL_BCE_HIST)
    with zipfile.ZipFile(io.BytesIO(brut)) as z:
        texte = z.read(z.namelist()[0]).decode("utf-8")
    lignes = list(csv.reader(io.StringIO(texte)))
    entete = [c.strip() for c in lignes[0]]
    res = {}
    for l in lignes[1:]:
        d = lire_date(l[0])
        if not d or d < debut:
            continue
        par_eur = {entete[i]: nombre(l[i]) for i in range(1, min(len(l), len(entete)))}
        usd = par_eur.get("USD")
        if not usd:
            continue
        jour = {}
        for dev in PAIRES:
            x = par_eur.get(dev)
            if x:
                jour[dev] = usd / x  # dollars pour une unité de la devise
        jour["EUR"] = usd
        res[d] = jour
    if not res:
        raise RuntimeError("fichier BCE vide")
    return res


def avec_report(serie, jour, max_jours=4):
    """Valeur du jour, ou la dernière connue il y a 4 jours au plus (jours fériés différents)."""
    for k in range(max_jours + 1):
        v = serie.get(jour - dt.timedelta(days=k))
        if v is not None:
            return v
    return None


def mco(X, y):
    """Moindres carrés ordinaires (équations normales, élimination de Gauss)."""
    k = len(X[0])
    A = [[sum(r[i] * r[j] for r in X) for j in range(k)] for i in range(k)]
    b = [sum(r[i] * t for r, t in zip(X, y)) for i in range(k)]
    for c in range(k):
        piv = max(range(c, k), key=lambda r: abs(A[r][c]))
        if abs(A[piv][c]) < 1e-12:
            return None
        A[c], A[piv], b[c], b[piv] = A[piv], A[c], b[piv], b[c]
        for r in range(k):
            if r != c:
                f = A[r][c] / A[c][c]
                A[r] = [a - f * p for a, p in zip(A[r], A[c])]
                b[r] -= f * b[c]
    return [b[i] / A[i][i] for i in range(k)]


def modele(dates, prix, facteurs):
    X = [[1.0] + [f[i] for f in facteurs] for i in range(len(dates))]
    y = [math.log(p) for p in prix]
    coef = mco(X, y)
    if coef is None:
        return None
    ajust = [sum(c * x for c, x in zip(coef, r)) for r in X]
    resid = [a - b for a, b in zip(y, ajust)]
    moy = sum(y) / len(y)
    sst = sum((v - moy) ** 2 for v in y)
    r2 = 1 - sum(e * e for e in resid) / sst if sst else 0
    et = (sum(e * e for e in resid) / max(1, len(resid) - len(coef))) ** 0.5
    return {"coef": coef, "ajuste": ajust, "resid": resid, "r2": r2, "ecart_type": et}


def tester_sources():
    debut = dt.date.today() - dt.timedelta(days=40)
    res = {}
    for dev, conf in sources().items():
        try:
            s = taux_2ans(dev, conf, debut)
            dernier = max(s)
            res[dev] = {"ok": True, "points": len(s), "dernier": dernier.isoformat(), "valeur": s[dernier]}
        except RuntimeError as e:
            res[dev] = {"ok": False, "erreur": str(e), "source": conf.get("nom")}
    print(json.dumps(res, ensure_ascii=False))


def main():
    if "--sources" in sys.argv:
        tester_sources()
        return
    debut = dt.date.today() - dt.timedelta(days=260)
    try:
        fx = bce_historique(debut)
        vix = fred("VIXCLS", debut)
        petrole = fred("DCOILWTICO", debut)
    except RuntimeError as e:
        erreur(f"données de base indisponibles : {e}")
    conf = sources()
    taux, manquants = {}, {}
    us = {}
    for dev in ["USD", *PAIRES]:
        try:
            taux[dev] = taux_2ans(dev, conf[dev], debut)
        except RuntimeError as e:
            manquants[dev] = f"{conf[dev].get('nom')} : {e}"
    if "USD" not in taux:
        erreur(f"taux américain à 2 ans indisponible : {manquants.get('USD')}")
    us[2] = taux["USD"]
    try:
        us[5] = fred("DGS5", debut)
    except RuntimeError:
        pass

    jours = sorted(fx)
    lignes = []
    for dev, paire in PAIRES.items():
        if dev not in taux:
            lignes.append({"devise": dev, "paire": paire, "statut": "indisponible", "raison": manquants.get(dev)})
            continue
        mat = conf[dev].get("maturite", 2)
        if mat not in us:
            lignes.append({"devise": dev, "paire": paire, "statut": "indisponible",
                           "raison": f"taux américain à {mat} ans indisponible"})
            continue
        d_ok, prix, spread, lvix, lpet = [], [], [], [], []
        for j in jours:
            p = fx[j].get(dev)
            a, b = avec_report(taux[dev], j), avec_report(us[mat], j)
            v, o = avec_report(vix, j), avec_report(petrole, j)
            if None in (p, a, b, v) or (dev == "CAD" and (o is None or o <= 0)):
                continue
            d_ok.append(j)
            prix.append(p)
            spread.append(a - b)
            lvix.append(math.log(v))
            lpet.append(math.log(o) if dev == "CAD" else 0.0)
        if len(d_ok) < 60:
            lignes.append({"devise": dev, "paire": paire, "statut": "indisponible",
                           "raison": f"historique trop court ({len(d_ok)} jours communs)"})
            continue
        n = min(FENETRE, len(d_ok))
        sl = slice(len(d_ok) - n, None)
        facteurs = [spread[sl], lvix[sl]] + ([lpet[sl]] if dev == "CAD" else [])
        m = modele(d_ok[sl], prix[sl], facteurs)
        if m is None or m["ecart_type"] == 0:
            lignes.append({"devise": dev, "paire": paire, "statut": "indisponible", "raison": "calcul impossible"})
            continue
        e = m["resid"][-1]
        z = e / m["ecart_type"]
        juste_usd = math.exp(m["ajuste"][-1])
        inverse = paire.startswith("USD/")
        cours = 1 / prix[-1] if inverse else prix[-1]
        juste = 1 / juste_usd if inverse else juste_usd
        i20 = max(0, len(d_ok) - 21)
        # Séries pour le graphique (cours, juste valeur, bande de ±1,5 écart-type), cotation usuelle.
        conv = (lambda x: 1 / x) if inverse else (lambda x: x)
        serie = {"dates": [d.isoformat() for d in d_ok[sl]],
                 "cours": [round(conv(x), 5) for x in prix[sl]],
                 "juste": [round(conv(math.exp(a)), 5) for a in m["ajuste"]],
                 "haut": [round(conv(math.exp(a + SEUIL_Z * m["ecart_type"])), 5) for a in m["ajuste"]],
                 "bas": [round(conv(math.exp(a - SEUIL_Z * m["ecart_type"])), 5) for a in m["ajuste"]]}
        # Lien du cours avec son propre écart de taux : corrélation des variations sur 2 jours, 20 et 60 jours.
        def corr_var(k):
            xs = [spread[i] - spread[i - 2] for i in range(len(d_ok) - k, len(d_ok)) if i >= 2]
            ys = [math.log(prix[i] / prix[i - 2]) for i in range(len(d_ok) - k, len(d_ok)) if i >= 2]
            nn = len(xs)
            if nn < 10:
                return None
            mx, my = sum(xs) / nn, sum(ys) / nn
            vx = sum((x - mx) ** 2 for x in xs)
            vy = sum((y - my) ** 2 for y in ys)
            if not vx or not vy:
                return None
            return round(sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (vx * vy) ** 0.5, 2)
        lecture = ("plus cher que ses moteurs" if z >= SEUIL_Z else
                   "moins cher que ses moteurs" if z <= -SEUIL_Z else "proche de ses moteurs")
        lignes.append({
            "devise": dev, "paire": paire, "date": d_ok[-1].isoformat(), "statut": "ok",
            "cours": round(cours, 4), "juste_valeur": round(juste, 4),
            "ecart_pct": round(e * 100, 2), "z": round(z, 2), "r2": round(m["r2"], 2),
            "fiable": m["r2"] >= R2_MIN, "lecture": lecture if m["r2"] >= R2_MIN else "modèle peu fiable",
            "spread_pb": round(spread[-1] * 100), "var_spread_20j_pb": round((spread[-1] - spread[i20]) * 100),
            "var_cours_20j_pct": round((prix[-1] / prix[i20] - 1) * 100, 2),
            "jours": n, "maturite": mat,
            "corr_ecart_taux_20j": corr_var(20), "corr_ecart_taux_60j": corr_var(60),
            "facteurs": "écart de taux %d ans, VIX%s" % (mat, ", pétrole" if dev == "CAD" else ""),
            "serie": serie,
        })
    ok = [l for l in lignes if l.get("statut") == "ok"]
    date = max((l["date"] for l in ok), default=None)
    if ok:
        fichier = chemin("valeur.csv")
        existe = os.path.exists(fichier)
        anciennes = set()
        if existe:
            with open(fichier, newline="", encoding="utf-8") as f:
                anciennes = {(r["date"], r["devise"]) for r in csv.DictReader(f)}
        with open(fichier, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if not existe:
                w.writerow(["date", "devise", "cours", "juste_valeur", "ecart_pct", "z", "r2"])
            for l in ok:
                if (l["date"], l["devise"]) not in anciennes:
                    w.writerow([l["date"], l["devise"], l["cours"], l["juste_valeur"], l["ecart_pct"], l["z"], l["r2"]])
    complet = {"date": date, "fenetre_jours": FENETRE, "lignes": lignes, "manquants": manquants}
    ecrire_json(os.path.join("donnees", "valeur.json"), complet)  # lu par publier.py pour les graphiques
    resume = {**complet, "lignes": [{k: v for k, v in l.items() if k != "serie"} for l in lignes]}
    print(json.dumps(resume, ensure_ascii=False))


if __name__ == "__main__":
    main()
