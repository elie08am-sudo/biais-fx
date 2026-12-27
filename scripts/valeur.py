"""Le prix est-il là où ses moteurs disent qu'il devrait être ? (juste valeur de court terme)

Usage :
    python scripts/valeur.py            # calcule, enregistre valeur.csv et donnees/valeur.json, résumé JSON
    python scripts/valeur.py --sources  # teste seulement chaque source de taux

Méthode : celle des modèles de « juste valeur de court terme » des banques. ING, par exemple,
explique le cours par régression glissante sur l'écart de taux à 2 ans, la performance relative des
actions, la pente relative des courbes, le sentiment de risque et, pour les devises de matières
premières, leurs prix ; un écart de plus de 1,5 écart-type est jugé notable. Version du bot, faute
de données gratuites pour les actions étrangères : pour chaque devise face au dollar,

    ln(cours en dollars) = a + b × écart de taux 2 ans + c × écart de pente (10 ans − 2 ans)
                           + d × ln(VIX) [+ e × ln(pétrole) pour le CAD]

Trois précautions pour que le résultat soit exploitable :
1. **Hors échantillon** : la juste valeur du jour est calculée avec des coefficients estimés sur les
   120 jours de bourse qui précèdent, sans le jour lui-même (le modèle ne « voit » pas le cours
   qu'il juge). Le graphique montre la juste valeur telle qu'elle était calculée chaque jour.
2. **Qualité** : R² de la fenêtre d'estimation ; en dessous de 0,4, le résultat est « peu fiable ».
3. **Historique de l'indicateur** : sur les 12 derniers mois, chaque fois que l'écart a franchi
   ±1,5 écart-type, s'est-il réduit de moitié dans les 10 jours de bourse suivants, et le cours
   est-il allé vers la juste valeur ? Ces taux disent si l'indicateur a servi pour cette devise.

Ce n'est pas une prévision. Uniquement la bibliothèque standard de Python.
"""
import csv
import datetime as dt
import io
import json
import math
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import chemin, ecrire_json, erreur, lire_json  # noqa: E402

UA = "biais-fx-bot/2.0 (usage personnel; github.com/elie08am-sudo/biais-fx)"
FENETRE = 120        # jours de bourse pour estimer le modèle (convention personnelle)
HISTORIQUE = 250     # jours de bourse sur lesquels on teste l'indicateur (environ un an)
HORIZON = 10         # jours de bourse : le délai de fermeture testé (horizon de 7 à 14 jours)
SEUIL_Z = 1.5        # écart notable (seuil utilisé par ING pour ses modèles de valorisation)
R2_MIN = 0.4         # en dessous, le modèle explique trop mal le cours (convention personnelle)
URL_BCE_HIST = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"
URL_FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"
PAIRES = {"EUR": "EUR/USD", "GBP": "GBP/USD", "AUD": "AUD/USD", "NZD": "NZD/USD",
          "JPY": "USD/JPY", "CHF": "USD/CHF", "CAD": "USD/CAD"}
ECB_YC = ("https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_{}Y"
          "?format=csvdata&startPeriod={{debut}}")
MOF = ["https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv",
       "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv"]
BOE = ("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes"
       "&Datefrom={{debut_boe}}&Dateto=now&SeriesCodes={}&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N")
RBNZ = "https://rbnz.govt.nz/-/media/project/sites/rbnz/files/statistics/series/b/b2/hb2-daily-close.xlsx"

# Sources officielles et gratuites des rendements souverains. Pour chaque devise : le 2 ans
# (obligatoire) et le 10 ans (pour la pente ; facultatif). Le fichier sources_taux2a.json, à la
# racine du dépôt, peut remplacer une entrée sans toucher au code.
SOURCES = {
    "USD": {"nom": "Trésor américain via FRED",
            "2": {"urls": [URL_FRED.format("DGS2")], "date": 0, "valeur": 1},
            "10": {"urls": [URL_FRED.format("DGS10")], "date": 0, "valeur": 1},
            "5": {"urls": [URL_FRED.format("DGS5")], "date": 0, "valeur": 1}},
    "EUR": {"nom": "BCE, courbe des États de la zone euro notés AAA",
            "2": {"urls": [ECB_YC.format(2)], "date": "TIME_PERIOD", "valeur": "OBS_VALUE"},
            "10": {"urls": [ECB_YC.format(10)], "date": "TIME_PERIOD", "valeur": "OBS_VALUE"}},
    "JPY": {"nom": "ministère des Finances du Japon",
            "2": {"urls": MOF, "date": "Date", "valeur": "2Y"},
            "10": {"urls": MOF, "date": "Date", "valeur": "10Y"}},
    "CAD": {"nom": "Banque du Canada (Valet)",
            "2": {"urls": ["https://www.bankofcanada.ca/valet/observations/BD.CDN.2YR.DQ.YLD/csv?start_date={debut}"],
                  "date": "date", "valeur": "BD.CDN.2YR.DQ.YLD"},
            "10": {"urls": ["https://www.bankofcanada.ca/valet/observations/BD.CDN.10YR.DQ.YLD/csv?start_date={debut}"],
                   "date": "date", "valeur": "BD.CDN.10YR.DQ.YLD"}},
    "AUD": {"nom": "RBA, tableau F2",
            "2": {"urls": ["https://www.rba.gov.au/statistics/tables/csv/f2-data.csv"], "date": 0, "valeur": "FCMYGBAG2"},
            "10": {"urls": ["https://www.rba.gov.au/statistics/tables/csv/f2-data.csv"], "date": 0, "valeur": "FCMYGBAG10"}},
    "NZD": {"nom": "RBNZ, tableau B2 (clôture quotidienne, fichier Excel)",
            "2": {"urls": [RBNZ], "format": "xlsx", "contient": ["2 year"], "groupe": ["overnment bond"]},
            "10": {"urls": [RBNZ], "format": "xlsx", "contient": ["10 year"], "groupe": ["overnment bond"]}},
    "GBP": {"nom": "Banque d'Angleterre, courbe des gilts (archive quotidienne et mois en cours)",
            "2": {"urls": ["boe"], "format": "boe", "maturite": 2}, "10": {"urls": ["boe"], "format": "boe", "maturite": 10}},
    "CHF": {"nom": "BNS, portail de données (À VÉRIFIER)",
            "2": {"urls": ["https://data.snb.ch/api/cube/rendoblid/data/csv/en"],
                  "date": "Date", "valeur": "Value", "filtre": {"D0": "2J"}},
            "10": {"urls": ["https://data.snb.ch/api/cube/rendoblid/data/csv/en"],
                   "date": "Date", "valeur": "Value", "filtre": {"D0": "10J0"}}},
}
FORMATS_DATE = ("%Y-%m-%d", "%Y/%m/%d", "%d-%b-%Y", "%d %b %Y", "%d.%m.%Y", "%d/%m/%Y", "%Y-%m")
_CACHE = {}


def telecharger(url):
    if url in _CACHE:
        return _CACHE[url]
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=90) as rep:
            _CACHE[url] = rep.read()
            return _CACHE[url]
    except (urllib.error.URLError, TimeoutError) as e:
        raise RuntimeError(f"téléchargement impossible ({getattr(e, 'code', '')} {getattr(e, 'reason', e)})")


def lire_date(x):
    x = str(x).strip().strip('"')
    for f in FORMATS_DATE:
        try:
            return dt.datetime.strptime(x, f).date()
        except ValueError:
            continue
    return None


def nombre(x):
    try:
        v = float(str(x).strip().strip('"').replace(",", "."))
    except (ValueError, AttributeError):
        return None
    return v if math.isfinite(v) else None


def lire_csv_serie(texte, col_date, col_valeur, filtre=None):
    """Trouve la ligne d'en-tête (celle qui contient la colonne voulue), puis lit date et valeur."""
    sep = ";" if texte.count(";") > texte.count(",") else ","
    lignes = list(csv.reader(io.StringIO(texte), delimiter=sep))
    entete, debut = None, 0
    if isinstance(col_valeur, str):
        for i, l in enumerate(lignes):
            cellules = [c.strip().strip('"') for c in l]
            if col_valeur in cellules:
                entete, debut = cellules, i + 1
                break
        if entete is None:
            raise RuntimeError(f"colonne « {col_valeur} » introuvable")
    idx_v = entete.index(col_valeur) if entete else col_valeur
    idx_d = (entete.index(col_date) if isinstance(col_date, str) else col_date) if entete else col_date
    if filtre and (not entete or any(k not in entete for k in filtre)):
        raise RuntimeError(f"colonne de filtre {list(filtre)} introuvable : série ambiguë, refusée")
    idx_f = {entete.index(k): v for k, v in (filtre or {}).items()}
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


def lire_xlsx_serie(brut, contient, groupe=()):
    """Lecteur minimal de fichier Excel (première feuille). Cherche la colonne dont les cellules
    d'en-tête (les lignes avant la première date) contiennent tous les mots de `contient` et, dans la même colonne
    ou dans un en-tête de groupe à sa gauche, un mot de `groupe`. Dates : nombres Excel ou texte."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(brut)) as z:
        partages = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
                partages.append("".join(t.text or "" for t in si.iter("{%s}t" % ns["m"])))
        feuilles = sorted(n for n in z.namelist() if n.startswith("xl/worksheets/sheet"))
        racine = ET.fromstring(z.read(feuilles[0]))
    lignes = []
    for row in racine.iter("{%s}row" % ns["m"]):
        cellules = {}
        for c in row.findall("m:c", ns):
            ref = re.match(r"([A-Z]+)", c.get("r", "A")).group(1)
            col = 0
            for ch in ref:
                col = col * 26 + ord(ch) - 64
            v = c.find("m:v", ns)
            if c.get("t") == "inlineStr":
                val = "".join(t.text or "" for t in c.iter("{%s}t" % ns["m"]))
            elif v is None:
                continue
            else:
                val = partages[int(v.text)] if c.get("t") == "s" else v.text
            cellules[col - 1] = val
        lignes.append(cellules)
    def date_de(x):
        n = nombre(x)
        return (dt.date(1899, 12, 30) + dt.timedelta(days=int(n))) if n and n > 20000 else lire_date(x or "")
    premiere = next((i for i, l in enumerate(lignes) if l.get(0) is not None and date_de(l.get(0))), len(lignes))
    entetes = lignes[:premiere]
    largeur = max((max(l) for l in entetes if l), default=0) + 1
    cible = None
    for col in range(1, largeur):
        textes = " | ".join(str(l.get(col, "")) for l in entetes).lower()
        groupe_ok = not groupe or any(g.lower() in textes for g in groupe)
        if not groupe_ok:  # en-tête de groupe fusionné : chercher à gauche dans la même ligne
            for l in entetes:
                gauche = [str(l.get(k, "")) for k in range(col, 0, -1) if l.get(k)]
                if gauche and any(g.lower() in gauche[0].lower() for g in groupe):
                    groupe_ok = True
                    break
        if all(m.lower() in textes for m in contient) and groupe_ok:
            cible = col
            break
    if cible is None:
        raise RuntimeError(f"colonne {contient} introuvable dans le fichier Excel")
    serie = {}
    for l in lignes[premiere:]:
        d0, v = l.get(0), nombre(l.get(cible))
        if d0 is None or v is None:
            continue
        d = date_de(d0)
        if d:
            serie[d] = v
    if not serie:
        raise RuntimeError("fichier Excel sans données lisibles")
    return serie


def sources():
    s = {k: json.loads(json.dumps(v)) for k, v in SOURCES.items()}
    for dev, conf in (lire_json("sources_taux2a.json", {}) or {}).items():
        if dev in s and isinstance(conf, dict):
            for k, v in conf.items():
                if isinstance(v, dict) and isinstance(s[dev].get(k), dict):
                    s[dev][k].update(v)
                else:
                    s[dev][k] = v
    return s


def serie_taux(conf, debut, age_max=10):
    if not conf or not conf.get("urls"):
        raise RuntimeError("pas d'adresse")
    serie = {}
    for url in conf["urls"]:
        if conf.get("format") == "boe":      # classeurs de la Banque d'Angleterre, lus par sources.py
            import sources as src_
            serie.update(src_.boe_nominal()[conf["maturite"]])
            continue
        url = url.format(debut=debut.isoformat(), debut_boe=debut.strftime("%d/%b/%Y"))
        brut = telecharger(url)
        if conf.get("format") == "xlsx":
            serie.update(lire_xlsx_serie(brut, conf.get("contient", []), conf.get("groupe", [])))
        else:
            serie.update(lire_csv_serie(brut.decode("utf-8", errors="replace"), conf.get("date", 0),
                                        conf.get("valeur", 1), conf.get("filtre")))
    serie = {d: v for d, v in serie.items() if d >= debut}
    if not serie:
        raise RuntimeError("aucune donnée récente")
    # Contrôles : niveau plausible, pas de saut quotidien absurde (signe d'une série mélangée).
    if any(not -2 <= v <= 25 for v in serie.values()):
        raise RuntimeError("valeurs hors de la plage plausible d'un rendement (-2 % à 25 %)")
    jours = sorted(serie)
    sauts = sum(1 for a, b in zip(jours, jours[1:]) if abs(serie[b] - serie[a]) > 0.6)
    if sauts > 3:
        raise RuntimeError(f"{sauts} sauts de plus de 60 pb en un jour : série probablement mélangée")
    if (dt.date.today() - jours[-1]).days > age_max:
        raise RuntimeError(f"dernière valeur trop ancienne ({jours[-1].isoformat()})")
    return serie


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
        jour = {dev: usd / par_eur[dev] for dev in PAIRES if par_eur.get(dev)}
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
    """Moindres carrés ordinaires (équations normales, élimination de Gauss avec pivot)."""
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


def estimer(X, y):
    coef = mco(X, y)
    if coef is None:
        return None
    ajust = [sum(c * x for c, x in zip(coef, r)) for r in X]
    resid = [a - b for a, b in zip(y, ajust)]
    moy = sum(y) / len(y)
    sst = sum((v - moy) ** 2 for v in y)
    r2 = 1 - sum(e * e for e in resid) / sst if sst else 0
    et = (sum(e * e for e in resid) / max(1, len(resid) - len(coef))) ** 0.5
    return {"coef": coef, "r2": r2, "ecart_type": et}


def corr(xs, ys):
    n = len(xs)
    if n < 10:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    if not vx or not vy:
        return None
    return round(sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (vx * vy) ** 0.5, 2)


def tester_sources():
    debut = dt.date.today() - dt.timedelta(days=40)
    res = {}
    for dev, conf in sources().items():
        for mat in ("2", "10"):
            try:
                s = serie_taux(conf.get(mat), debut)
                dernier = max(s)
                res[f"{dev} {mat} ans"] = {"ok": True, "points": len(s), "dernier": dernier.isoformat(),
                                           "valeur": s[dernier]}
            except (RuntimeError, zipfile.BadZipFile, ET.ParseError) as e:
                res[f"{dev} {mat} ans"] = {"ok": False, "erreur": str(e), "source": conf.get("nom")}
    print(json.dumps(res, ensure_ascii=False))


def analyser(dev, paire, d_ok, prix, facteurs, noms):
    """Juste valeur hors échantillon, jour par jour, sur l'historique disponible."""
    y = [math.log(p) for p in prix]
    X = [[1.0] + [f[i] for f in facteurs] for i in range(len(d_ok))]
    debut = max(FENETRE, len(d_ok) - HISTORIQUE)
    temps_reel = []  # (index, juste valeur log, écart-type, résidu)
    for t in range(debut, len(d_ok)):
        m = estimer(X[t - FENETRE:t], y[t - FENETRE:t])
        if m is None or not m["ecart_type"]:
            continue
        ajuste = sum(c * x for c, x in zip(m["coef"], X[t]))
        temps_reel.append((t, ajuste, m["ecart_type"], y[t] - ajuste, m["r2"]))
    if not temps_reel:
        return None
    t, ajuste, et, resid, r2 = temps_reel[-1]
    z = resid / et
    # Historique de l'indicateur : épisodes où |z| franchit le seuil.
    zs = {tt: rr / ee for tt, _, ee, rr, _ in temps_reel}
    episodes = reduits = bon_sens = 0
    gains = []
    for tt, aa, ee, rr, _ in temps_reel:
        zt, zp = rr / ee, zs.get(tt - 1)
        if abs(zt) < SEUIL_Z or zp is None or abs(zp) >= SEUIL_Z or tt + HORIZON >= len(d_ok):
            continue
        fut = zs.get(tt + HORIZON)
        if fut is None:
            continue
        episodes += 1
        reduits += abs(fut) <= abs(zt) / 2
        mouvement = (y[tt + HORIZON] - y[tt]) * (-1 if zt > 0 else 1)
        bon_sens += mouvement > 0
        gains.append(mouvement * 100)
    inverse = paire.startswith("USD/")

    def conv(lv):
        return 1 / math.exp(lv) if inverse else math.exp(lv)
    recent = temps_reel[-FENETRE:]
    serie = {"dates": [d_ok[tt].isoformat() for tt, *_ in recent],
             "cours": [round(conv(y[tt]), 5) for tt, *_ in recent],
             "juste": [round(conv(a), 5) for _, a, *_ in recent],
             "haut": [round(conv(a + (-1 if inverse else 1) * SEUIL_Z * e), 5) for _, a, e, *_ in recent],
             "bas": [round(conv(a - (-1 if inverse else 1) * SEUIL_Z * e), 5) for _, a, e, *_ in recent],
             "z": [round(r / e, 2) for _, _, e, r, _ in recent]}
    i20 = max(0, t - 20)
    sp = facteurs[0]
    var2 = [(sp[i] - sp[i - 2], y[i] - y[i - 2]) for i in range(max(2, t - 59), t + 1)]
    fiable = r2 >= R2_MIN and abs(z) <= 4
    alerte = "écart extrême : vérifier les données" if abs(z) > 4 else ""
    # Convention de la paire : positif = cours au-dessus de sa juste valeur.
    z_paire = -z if inverse else z
    ecart_paire = (math.exp(-resid) - 1) * 100 if inverse else (math.exp(resid) - 1) * 100
    base, cotee = paire.split("/")
    if z_paire >= SEUIL_Z:
        lecture = f"{paire} au-dessus de sa juste valeur"
    elif z_paire <= -SEUIL_Z:
        lecture = f"{paire} sous sa juste valeur"
    else:
        lecture = "dans la zone normale"
    return {
        "devise": dev, "paire": paire, "date": d_ok[t].isoformat(), "statut": "ok",
        "cours": round(conv(y[t]), 4), "juste_valeur": round(conv(ajuste), 4),
        "ecart_pct": round(resid * 100, 2), "z": round(z, 2), "r2": round(r2, 2), "fiable": fiable,
        "ecart_paire_pct": round(ecart_paire, 2), "z_paire": round(z_paire, 2),
        "ecart_points": round(conv(y[t]) - conv(ajuste), 4), "alerte": alerte,
        "lecture": lecture if fiable else ("modèle peu fiable" + (f" ({alerte})" if alerte else "")),
        "spread_pb": round(sp[t] * 100), "var_spread_20j_pb": round((sp[t] - sp[i20]) * 100),
        "var_cours_20j_pct": round((math.exp(y[t] - y[i20]) - 1) * 100, 2),
        "corr_ecart_taux_20j": corr([a for a, _ in var2[-20:]], [b for _, b in var2[-20:]]),
        "corr_ecart_taux_60j": corr([a for a, _ in var2], [b for _, b in var2]),
        "facteurs": noms, "jours_estimation": FENETRE,
        "historique": {"jours_testes": len(temps_reel), "episodes": episodes,
                       "ecart_reduit_de_moitie_pct": round(100 * reduits / episodes) if episodes else None,
                       "cours_vers_juste_valeur_pct": round(100 * bon_sens / episodes) if episodes else None,
                       "mouvement_moyen_pct": round(sum(gains) / len(gains), 2) if gains else None,
                       "horizon_jours": HORIZON},
        "serie": serie,
    }


def main():
    if "--sources" in sys.argv:
        tester_sources()
        return
    debut = dt.date.today() - dt.timedelta(days=560)
    try:
        fx = bce_historique(debut)
        vix = fred("VIXCLS", debut)
        petrole = fred("DCOILWTICO", debut)
    except RuntimeError as e:
        erreur(f"données de base indisponibles : {e}")
    conf = sources()
    taux, manquants = {}, {}
    for dev in ["USD", *PAIRES]:
        c = conf[dev]
        taux[dev] = {}
        for mat in ("2", "10", "5"):
            if mat not in c:
                continue
            try:
                taux[dev][mat] = serie_taux(c[mat], debut)
            except (RuntimeError, zipfile.BadZipFile, ET.ParseError) as e:
                if mat == "2":
                    manquants[dev] = f"{c.get('nom')} : {e}"
    if "2" not in taux["USD"]:
        erreur(f"taux américain à 2 ans indisponible : {manquants.get('USD')}")

    jours = sorted(fx)
    lignes = []
    for dev, paire in PAIRES.items():
        c = conf[dev]
        if "2" not in taux[dev]:
            lignes.append({"devise": dev, "paire": paire, "statut": "indisponible", "raison": manquants.get(dev)})
            continue
        mat = str(c.get("maturite", 2))
        us_court = taux["USD"].get(mat)
        if us_court is None:
            lignes.append({"devise": dev, "paire": paire, "statut": "indisponible",
                           "raison": f"taux américain à {mat} ans indisponible"})
            continue
        avec_pente = "10" in taux[dev] and "10" in taux["USD"]
        d_ok, prix, f_sp, f_pente, f_vix, f_pet = [], [], [], [], [], []
        for j in jours:
            p = fx[j].get(dev)
            a, b = avec_report(taux[dev]["2"], j), avec_report(us_court, j)
            v = avec_report(vix, j)
            o = avec_report(petrole, j) if dev == "CAD" else 1.0
            pente = 0.0
            if avec_pente:
                a10, b10 = avec_report(taux[dev]["10"], j), avec_report(taux["USD"]["10"], j)
                if a10 is None or b10 is None:
                    continue
                pente = (a10 - a) - (b10 - b)
            if None in (p, a, b, v, o) or o <= 0:
                continue
            d_ok.append(j)
            prix.append(p)
            f_sp.append(a - b)
            f_pente.append(pente)
            f_vix.append(math.log(v))
            f_pet.append(math.log(o))
        if len(d_ok) < FENETRE + 20:
            lignes.append({"devise": dev, "paire": paire, "statut": "indisponible",
                           "raison": f"historique trop court ({len(d_ok)} jours communs)"})
            continue
        facteurs, noms = [f_sp], [f"écart de taux {mat} ans"]
        if avec_pente:
            facteurs.append(f_pente)
            noms.append("écart de pente 10-2 ans")
        facteurs.append(f_vix)
        noms.append("VIX")
        if dev == "CAD":
            facteurs.append(f_pet)
            noms.append("pétrole")
        res = analyser(dev, paire, d_ok, prix, facteurs, ", ".join(noms))
        if res is None:
            lignes.append({"devise": dev, "paire": paire, "statut": "indisponible", "raison": "calcul impossible"})
            continue
        res["maturite"] = int(mat)
        lignes.append(res)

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
    ecrire_json(os.path.join("donnees", "valeur.json"), complet)  # lu par Claude à l'étape des données
    resume = {**complet, "lignes": [{k: v for k, v in l.items() if k != "serie"} for l in lignes]}
    print(json.dumps(resume, ensure_ascii=False))


if __name__ == "__main__":
    main()
