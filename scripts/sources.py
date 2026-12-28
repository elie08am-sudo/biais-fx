"""Collecte de données fondamentales gratuites et sans clé, pour les 8 devises et les 7 échéances.

    python scripts/sources.py tester [id…] # chaque source (ou celles nommées) répond-elle, avec une série récente ?
    python scripts/sources.py collecter    # télécharge tout, calcule, écrit donnees/ et site/donnees.json
    python scripts/sources.py fil [heures] # fils d'actualité et de banques centrales (36 h par défaut)

Écrit par « collecter » :
    donnees/fiches/<DEVISE>.md et MONDE.md   ce que Claude lit avant de remplir la grille
    donnees/indicateurs.json                 les séries calculées
    site/donnees.json                        ce que la page affiche (sans les séries sous licence)
    probabilites.csv                         probabilités de réunion relevées chaque jour (à committer)
    indicateurs.csv                          chaque nouvelle valeur, avec le jour où elle a été vue (à committer)
    sources_etat.json                        dernière réussite et dernière erreur de chaque source (à committer)

Une source en panne n'arrête rien : elle est notée en échec et les autres continuent.
sources_corrections.json, à la racine, peut remplacer l'adresse ou les paramètres d'une source :
    {"<id de la source>": {"url": "https://…", "params": {...}}}
"""
import calendar
import concurrent.futures as cf
import csv
import datetime as dt
import email.utils
import html
import io
import json
import math
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import DEVISES, chemin, ecrire_json, lire_json  # noqa: E402

UA = "biais-fx-bot/3.0 (usage personnel; github.com/elie08am-sudo/biais-fx)"
AUJ = dt.date.today()
DEBUT = AUJ - dt.timedelta(days=366 * 11)          # assez pour une moyenne de dix ans
J, M, L = ["1j", "1s", "2s"], ["1m", "3m"], ["6m", "1a"]
AGE_MAX = {"J": 12, "S": 24, "M": 110, "T": 230, "A": 450}   # au-delà, la valeur n'est plus présentée comme actuelle
FENETRES = {"1s": 7, "1m": 30, "3m": 91, "1a": 365}
_verrous, _dernier, _pannes, _verrou_global = {}, {}, {}, threading.Lock()


# ================================================================ téléchargement

def telecharger(url, corps=None, delai=60, essais=3, pause=0.0):
    """Deux connexions au plus par site ; `pause` impose un délai entre deux requêtes au même site.
    Un site qui a échoué trois fois de suite n'est plus sollicité pendant ce passage."""
    hote = urllib.parse.urlsplit(url).netloc
    with _verrou_global:
        verrou = _verrous.setdefault(hote, threading.Semaphore(1 if pause else 2))
    with verrou:
        for essai in range(essais):
            if _pannes.get(hote, 0) >= 3:
                raise RuntimeError(f"{hote} ne répond pas (abandonné pour ce passage)")
            if pause:
                time.sleep(max(0, _dernier.get(hote, 0) + pause - time.time()))
            req = urllib.request.Request(url, data=corps, headers={"User-Agent": UA, "Accept": "*/*"})
            if corps:
                req.add_header("Content-Type", "application/json")
            try:
                with urllib.request.urlopen(req, timeout=delai) as r:
                    brut = r.read()
                    _pannes[hote] = 0
                    return brut
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503, 504):
                    _pannes[hote] = _pannes.get(hote, 0) + 1
                if e.code in (400, 401, 403, 404, 410) or essai == essais - 1:
                    raise RuntimeError(f"HTTP {e.code}") from None
                if e.code in (429, 503):         # le site demande de ralentir
                    time.sleep(10 * (essai + 1))
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                _pannes[hote] = _pannes.get(hote, 0) + 1
                if essai == essais - 1 or "Tunnel connection failed" in str(e):
                    raise RuntimeError(f"connexion impossible ({getattr(e, 'reason', e)})") from None
            finally:
                _dernier[hote] = time.time()
            time.sleep(3)
    raise RuntimeError("sans réponse")


def texte(url, **k):
    brut = telecharger(url, **k)
    for enc in ("utf-8-sig", "cp932", "latin-1"):
        try:
            return brut.decode(enc)
        except UnicodeDecodeError:
            continue
    return brut.decode("utf-8", "replace")


def nombre(x):
    try:
        v = float(str(x).replace("\u2212", "-").replace(",", "").strip())
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def fin_mois(a, m):
    return dt.date(a, m, calendar.monthrange(a, m)[1])


def date_de(x, freq="J"):
    """Date d'une observation. Une période (mois, trimestre) est datée de son dernier jour."""
    x = str(x).strip()
    m = re.fullmatch(r"(\d{4})-?Q([1-4])", x)
    if m:
        return fin_mois(int(m[1]), int(m[2]) * 3)
    m = re.fullmatch(r"(\d{4})-(\d{2})", x)
    if m:
        return fin_mois(int(m[1]), int(m[2]))
    if re.fullmatch(r"\d{4}", x):
        return dt.date(int(x), 12, 31)
    d = None
    for f in ("%Y-%m-%d", "%d-%b-%Y", "%d/%m/%Y", "%Y%m%d", "%d %b %Y", "%d-%b-%y", "%m/%d/%Y"):
        try:
            d = dt.datetime.strptime(x[:11].strip() if f != "%Y%m%d" else x[:8], f).date()
            break
        except ValueError:
            continue
    if d and freq == "M":
        d = fin_mois(d.year, d.month)
    elif d and freq == "T":
        d = fin_mois(d.year, (d.month - 1) // 3 * 3 + 3)
    return d


# ================================================================ lecteurs : un par format de source
# Chacun renvoie {clé d'indicateur: {date: valeur}}.

def l_fred(url, p):
    serie = {}
    for l in csv.reader(io.StringIO(texte(url))):
        if len(l) > 1:
            d, v = date_de(l[0], p.get("freq", "J")), nombre(l[1])
            if d and v is not None:
                serie[d] = v
    return {p["cle"]: serie}


def l_fred_ecart(url, p):
    """Écart entre deux séries mensuelles de FRED (la seconde est retranchée de la première)."""
    a = l_fred(url, {**p, "freq": "M"})[p["cle"]]
    b = l_fred(url.replace(p["a"], p["b"]), {**p, "freq": "M"})[p["cle"]]
    return {p["cle"]: {d: a[d] - b[d] for d in a if d in b}}


def l_ecb(url, p):
    serie = {}
    for l in csv.DictReader(io.StringIO(texte(url))):
        d, v = date_de(l.get("TIME_PERIOD", ""), p.get("freq", "J")), nombre(l.get("OBS_VALUE"))
        if d and v is not None:
            serie[d] = v
    return {p["cle"]: serie}


def l_ocde(url, p):
    """SDMX en CSV : p["cles"] associe (zone, valeur de la colonne p["par"]) à un indicateur."""
    res = {}
    for l in csv.DictReader(io.StringIO(texte(url, delai=120))):
        zone, par = l.get("REF_AREA"), l.get(p["par"]) if p.get("par") else ""
        dev = p["zones"].get(zone)
        fam = p["familles"].get(par)
        d, v = date_de(l.get("TIME_PERIOD", "")), nombre(l.get("OBS_VALUE"))
        if dev and fam and d and v is not None:
            # une série mensuelle l'emporte sur la trimestrielle du même pays
            res.setdefault((f"{fam}_{dev}", l.get("FREQ", "M")), {})[d] = v
    sortie = {}
    for (cle, freq), s in sorted(res.items(), key=lambda x: x[0][1] != "Q"):
        if cle not in sortie or max(s) >= max(sortie[cle]) - dt.timedelta(days=95):
            sortie[cle] = s
    return sortie


def l_fmi(url, p):
    """DataMapper : prévisions du World Economic Outlook, une valeur par an."""
    v = json.loads(texte(url, delai=120)).get("values", {}).get(p["ind"], {})
    res = {}
    for zone, dev in p["zones"].items():
        s = {dt.date(int(a), 12, 31): float(x) for a, x in (v.get(zone) or {}).items() if nombre(x) is not None}
        if s:
            res[f"{p['fam']}_{dev}"] = s
    return res


def l_eurostat(url, p):
    """JSON-stat : garde la première zone et le premier code qui ont des valeurs."""
    j = json.loads(texte(url, delai=90))
    dims, tailles = j["id"], j["size"]
    pos = {d: {k: i for k, i in j["dimension"][d]["category"]["index"].items()} for d in dims}
    pas, n = {}, 1
    for d, t in zip(reversed(dims), reversed(tailles)):
        pas[d], n = n, n * t
    res = {}
    for cle, codes in p["cles"].items():
        for geo in p["geos"]:
            if geo not in pos["geo"]:
                continue
            for code in codes:
                if code not in pos[p["dim"]]:
                    continue
                base = pos["geo"][geo] * pas["geo"] + pos[p["dim"]][code] * pas[p["dim"]]
                s = {}
                for t, i in pos["time"].items():
                    x = j["value"].get(str(base + i * pas["time"])) if isinstance(j["value"], dict) else None
                    if x is not None and date_de(t):
                        s[date_de(t)] = float(x)
                if s and cle not in res:
                    res[cle] = s
    return res


def l_valet(url, p):
    serie = {}
    for o in json.loads(texte(url)).get("observations", []):
        v = nombre((o.get(p["code"]) or {}).get("v"))
        if v is not None and date_de(o["d"], p.get("freq", "J")):
            serie[date_de(o["d"], p.get("freq", "J"))] = v
    return {p["cle"]: serie}


def l_rba(url, p):
    """Tableaux statistiques de la RBA : les colonnes sont choisies par leur titre."""
    lignes = list(csv.reader(io.StringIO(texte(url))))
    titres = next((l for l in lignes if l and l[0].strip().lower() == "title"), None)
    if not titres:
        raise RuntimeError("ligne « Title » introuvable")
    res = {}
    for cle, motif in p["cols"].items():
        col = next((i for i, t in enumerate(titres) if i and re.search(motif, t, re.I)), None)
        if col is None:
            continue
        s = {}
        for l in lignes:
            d = date_de(l[0], p.get("freq", "J")) if l and len(l) > col else None
            v = nombre(l[col]) if d else None
            if v is not None:
                s[d] = v
        if s:
            res[cle] = s
    if not res:
        raise RuntimeError("aucune colonne attendue : " + " | ".join(titres[1:12]))
    return res


def l_snb(url, p):
    t = texte(url, delai=120)
    lignes = list(csv.reader(io.StringIO(t), delimiter=";"))
    i = next((k for k, l in enumerate(lignes) if l and l[0].strip('"') == "Date"), None)
    if i is None:
        raise RuntimeError("en-tête introuvable")
    tete, res, codes = lignes[i], {}, set()
    dims = [k for k, c in enumerate(tete) if re.fullmatch(r"D\d+", c)]
    for l in lignes[i + 1:]:
        if len(l) < len(tete):
            continue
        code = "/".join(l[k] for k in dims)
        codes.add(code)
        d, v = date_de(l[0], p.get("freq", "J")), nombre(l[-1])
        for cle, attendu in p["codes"].items():
            if code == attendu and d and v is not None:
                res.setdefault(cle, {})[d] = v
    if not res:
        raise RuntimeError("codes disponibles : " + ", ".join(sorted(codes)[:25]))
    return res


def l_boj(url, p):
    j = json.loads(texte(url))
    if j.get("STATUS") != 200:
        raise RuntimeError(f"{j.get('MESSAGEID')} {j.get('MESSAGE')}")
    res = {}
    for s in j.get("RESULTSET") or []:
        cle = p["codes"].get(s.get("SERIES_CODE"))
        v = s.get("VALUES") or {}
        if cle:
            res[cle] = {date_de(str(d)): float(x) for d, x in zip(v.get("SURVEY_DATES", []), v.get("VALUES", []))
                        if x is not None and date_de(str(d))}
    return res


def l_mof_flux(url, p):
    """Achats nets de titres étrangers par les résidents japonais, par semaine (100 millions de yens)."""
    dette, actions = {}, {}
    motif = re.compile(r"(\d{4})[．.](\d{1,2})[．.](\d{1,2})\s*[～~〜-]\s*(?:(\d{4})[．.])?(\d{1,2})[．.](\d{1,2})")
    for l in csv.reader(io.StringIO(texte(url))):
        for i, c in enumerate(l[:4]):
            m = motif.search(c)
            if not m:
                continue
            nums = [x for x in (nombre(z) for z in l[i + 1:]) if x is not None]
            if len(nums) >= 6:
                an = int(m[4] or m[1])
                if not m[4] and int(m[5]) < int(m[2]):
                    an += 1
                d = dt.date(an, int(m[5]), int(m[6]))
                actions[d], dette[d] = nums[2] / 10, nums[5] / 10     # en milliards de yens
            break
    if not dette:
        raise RuntimeError("aucune semaine lisible")
    def cumul4(s):
        k = sorted(s)
        return {k[i]: sum(s[x] for x in k[i - 3:i + 1]) for i in range(3, len(k))}
    return {"flux_dette_JPY": cumul4(dette), "flux_actions_JPY": cumul4(actions)}


def courbe_boe(z, motif_fichier, maturites):
    """Courbes de la Banque d'Angleterre : feuille « spot curve », maturités en ligne d'en-tête."""
    import openpyxl
    res = {m: {} for m in maturites}
    for nom in z.namelist():
        if not re.search(motif_fichier, nom, re.I) or not nom.lower().endswith(".xlsx"):
            continue
        wb = openpyxl.load_workbook(io.BytesIO(z.read(nom)), read_only=True, data_only=True)
        feuille = next((f for f in wb.sheetnames if re.search(r"spot curve", f, re.I)), None)
        if not feuille:
            continue
        cols = None
        for l in wb[feuille].iter_rows(values_only=True):
            if cols is None:
                if l and isinstance(l[0], str) and l[0].strip().lower().startswith("years"):
                    cols = {m: i for i, x in enumerate(l) for m in maturites
                            if isinstance(x, (int, float)) and abs(x - m) < 1e-6}
                continue
            d = l[0].date() if isinstance(l[0], dt.datetime) else l[0] if isinstance(l[0], dt.date) else None
            if d:
                for m, i in cols.items():
                    if isinstance(l[i], (int, float)):
                        res[m][d] = float(l[i])
    return res


_BOE = {}
BOE_DERNIER = "https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/latest-yield-curve-data.zip"
BOE_ARCHIVE = "https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/glcnominalddata.zip"


def boe_nominal():
    """Rendements des gilts à 2, 5 et 10 ans : archive quotidienne depuis 2016 puis mois en cours."""
    if not _BOE:
        res = {2: {}, 5: {}, 10: {}}
        for url, motif in ((BOE_ARCHIVE, r"(20(1[6-9]|2\d)).*(present|20\d\d)|present"), (BOE_DERNIER, r"nominal")):
            with zipfile.ZipFile(io.BytesIO(telecharger(url, delai=180))) as z:
                for m, s in courbe_boe(z, motif, (2, 5, 10)).items():
                    res[m].update(s)
        if not res[2]:
            raise RuntimeError("courbe à 2 ans introuvable")
        _BOE.update(res)
    return _BOE


def l_boe_courbes(url, p):
    c = boe_nominal()
    return {"taux2_GBP": c[2], "taux10_GBP": c[10]}


def l_boe_ois(url, p):
    with zipfile.ZipFile(io.BytesIO(telecharger(url, delai=180))) as z:
        c = courbe_boe(z, r"ois", (1, 2))
    return {"ois1_GBP": c[1]}


def l_boe_iadb(url, p):
    import valeur
    return {p["cle"]: valeur.lire_csv_serie(texte(url), "DATE", p["code"])}


def l_valeur(url, p):
    """Rendements déjà lus par valeur.py (mêmes adresses, mêmes contrôles)."""
    import valeur
    conf = valeur.sources()[p["dev"]]
    res = {}
    for mat in ("2", "10"):
        if mat in conf:
            try:
                res[f"taux{mat}_{p['dev']}"] = valeur.serie_taux(conf[mat], DEBUT, p.get("age", 10))
            except RuntimeError as e:
                if mat == "2":
                    raise
                print(f"  ({p['dev']} {mat} ans : {e})", file=sys.stderr)
    return res


def l_ons(url, p):
    j = json.loads(texte(url))
    s = {}
    for l in j.get("months") or []:
        try:
            m = dt.datetime.strptime(l["month"][:3] + " " + l["year"], "%b %Y")
        except (KeyError, ValueError):
            continue
        v = nombre(l.get("value"))
        if v is not None:
            s[fin_mois(m.year, m.month)] = v
    return {p["cle"]: s}


def l_ofr(url, p):
    s = {}
    for l in csv.DictReader(io.StringIO(texte(url))):
        d, v = date_de(l.get("Date", "")), nombre(l.get("OFR FSI"))
        if d and v is not None:
            s[d] = v
    return {"stress_ofr": s}


def l_vix(url, p):
    s = {}
    for l in csv.DictReader(io.StringIO(texte(url))):
        try:
            d = dt.datetime.strptime(l["DATE"], "%m/%d/%Y").date()
        except (KeyError, ValueError):
            continue
        s[d] = nombre(l.get("CLOSE"))
    return {"vix": {d: v for d, v in s.items() if v is not None}}


def l_gpr(url, p):
    import xlrd
    f = xlrd.open_workbook(file_contents=telecharger(url, delai=120)).sheet_by_index(0)
    tete = [str(x) for x in f.row_values(0)]
    c_jour, c_val = tete.index("DAY"), tete.index("GPRD_MA7") if "GPRD_MA7" in tete else tete.index("GPRD")
    s = {}
    for i in range(1, f.nrows):
        d, v = date_de(str(int(f.cell_value(i, c_jour)))) if f.cell_value(i, c_jour) else None, nombre(f.cell_value(i, c_val))
        if d and v is not None:
            s[d] = v
    return {"gpr": s}


def l_ormuz(url, p):
    s = {}
    for f in json.loads(texte(url)).get("features", []):
        a = f.get("attributes", {})
        d = a.get("date")
        d = dt.datetime.fromtimestamp(d / 1000, dt.timezone.utc).date() if isinstance(d, (int, float)) else date_de(str(d))
        if d and nombre(a.get("n_total")) is not None:
            s[d] = float(a["n_total"])
    k = sorted(s)
    return {"ormuz": {k[i]: sum(s[x] for x in k[i - 6:i + 1]) / 7 for i in range(6, len(k))}}


def l_gdelt(url, p):
    j = json.loads(texte(url, pause=12))
    d = (j.get("timeline") or [{}])[0].get("data") or []
    return {p["cle"]: {date_de(x["date"][:8]): float(x["value"]) for x in d if date_de(x["date"][:8])}}


def l_bis(url, p):
    zones = {"US": "USD", "XM": "EUR", "GB": "GBP", "JP": "JPY", "CH": "CHF", "CA": "CAD", "AU": "AUD", "NZ": "NZD"}
    brut = telecharger(url, delai=180)
    if brut[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(brut)) as z:
            brut = z.read(z.namelist()[0])
    lect = csv.reader(io.StringIO(brut.decode("utf-8-sig", "replace")))
    tete = [c.split(":")[0].strip() for c in next(lect)]
    i_z, i_d, i_v = (tete.index(c) for c in ("REF_AREA", "TIME_PERIOD", "OBS_VALUE"))
    res = {}
    for l in lect:
        dev = zones.get(l[i_z].split(":")[0].strip()) if len(l) > max(i_z, i_d, i_v) else None
        if dev and len(l[i_d]) == 10 and l[i_d] >= str(AUJ.year - 10):
            d, v = date_de(l[i_d]), nombre(l[i_v])
            if d and v is not None:
                res.setdefault(f"{p['fam']}_{dev}", {})[d] = v
    return res


def l_cftc(url, p):
    import donnees
    return {f"position_{d}": {date_de(j): v for j, v in x} for d, x in donnees.cftc_api().items()}


# ================================================================ probabilités de réunion (marchés de prédiction)

BANQUES = {"USD": ("Fed", "fed decision in", r"^(us-)?fed-(interest-rates|decision)"),
           "EUR": ("BCE", "ecb decision in", r"^(ecb|european-central-bank)-.*(decision|interest-rates)"),
           "GBP": ("BoE", "bank of england decision in", r"^(bank-of-england|boe)-.*(decision|interest-rates)"),
           "JPY": ("BoJ", "bank of japan decision in", r"^(bank-of-japan|boj)-.*(decision|interest-rates)"),
           "CHF": ("BNS", "swiss national bank decision in", r"^(swiss-national-bank|snb)-.*(decision|interest-rates)"),
           "CAD": ("BoC", "bank of canada decision in", r"^(bank-of-canada|boc)-.*(decision|interest-rates)"),
           "AUD": ("RBA", "reserve bank of australia decision in", r"^(reserve-bank-of-australia|rba)-.*(decision|interest-rates)"),
           "NZD": ("RBNZ", "reserve bank of new zealand decision in", r"^(reserve-bank-of-new-zealand|rbnz)-.*(decision|interest-rates)")}
VOLUME_MINI = 20000   # sous ce volume échangé (en dollars), la cotation est signalée peu liquide (convention personnelle)


def pas_de(question):
    """Points de base décrits par la question d'un marché, ou None."""
    q = question.lower()
    if re.search(r"no change|unchanged|maintain|hold", q):
        return 0
    m = re.search(r"(\d+)\+?\s*(?:bps|basis points|bp)", q)
    if not m:
        return None
    if re.search(r"decreas|cut|lower", q):
        return -int(m[1])
    if re.search(r"increas|hike|rais", q):
        return int(m[1])
    return None


def nom_issue(pb, question):
    if pb == 0:
        return "statu quo"
    plus = " ou plus" if re.search(r"\d\+|or more", question) else ""
    return f"{'hausse' if pb > 0 else 'baisse'} {abs(pb)} pb{plus}"


def lire_polymarket(j, motif):
    """Réponse de l'API publique de Polymarket -> [{reunion, issues, volume, attendu_pb}], par date de réunion."""
    reunions = []
    for ev in j.get("events") or []:
        if not re.search(motif, ev.get("slug", "")) or ev.get("closed"):
            continue
        fin = date_de(str(ev.get("endDate", ""))[:10])
        issues, volume = [], 0.0
        for m in ev.get("markets") or []:
            noms, prix = m.get("outcomes"), m.get("outcomePrices")
            noms = json.loads(noms) if isinstance(noms, str) else noms
            prix = json.loads(prix) if isinstance(prix, str) else prix
            pb = pas_de(m.get("question", ""))
            if pb is None or not noms or not prix or "Yes" not in noms:
                continue
            issues.append({"pb": pb, "issue": nom_issue(pb, m["question"]), "p": float(prix[noms.index("Yes")])})
            volume += nombre(m.get("volume")) or 0
        total = sum(i["p"] for i in issues)
        if not fin or fin < AUJ or len(issues) < 2 or not 0.8 <= total <= 1.25:
            continue
        for i in issues:
            i["p"] = round(i["p"] / total * 100, 1)       # la somme des cotations s'écarte un peu de 100 %
        reunions.append({"reunion": fin.isoformat(), "volume": round(volume),
                         "issues": sorted(issues, key=lambda i: i["pb"]),
                         "attendu_pb": round(sum(i["p"] / 100 * i["pb"] for i in issues), 1)})
    uniques = {}
    for r in reunions:
        if r["reunion"] not in uniques or r["volume"] > uniques[r["reunion"]]["volume"]:
            uniques[r["reunion"]] = r
    return [uniques[k] for k in sorted(uniques)]


def l_polymarket(url, p):
    dev = p["dev"]
    reunions = lire_polymarket(json.loads(texte(url, pause=0.6)), BANQUES[dev][2])
    if not reunions:
        raise RuntimeError("aucune réunion à venir reconnue")
    PROBAS[dev] = {"banque": BANQUES[dev][0], "source": "Polymarket", "reunions": reunions}
    return {}


def l_kalshi(url, p):
    """Contrôle de la Fed par un second marché de prédiction (Kalshi, bourse régulée aux États-Unis)."""
    par = {}
    for m in json.loads(texte(url)).get("markets") or []:
        t = f"{m.get('title', '')} {m.get('yes_sub_title', '')} {m.get('subtitle', '')}"
        pb = 0 if re.search(r"maintain|no change|hold|0\s*bps", t, re.I) else pas_de(t)
        prix = nombre(m.get("last_price_dollars"))
        prix = prix if prix is not None else (nombre(m.get("last_price")) or 0) / 100
        if pb is not None:
            par.setdefault(m.get("event_ticker"), []).append((pb, prix, str(m.get("close_time", ""))[:10]))
    res = [{"reunion": max(x[2] for x in v), "attendu_pb": round(sum(x[0] * x[1] for x in v) / sum(x[1] for x in v), 1)}
           for v in par.values() if sum(x[1] for x in v) > 0.5]
    if not res:
        raise RuntimeError("aucun marché lisible")
    KALSHI[p["dev"]] = sorted(res, key=lambda r: r["reunion"])
    return {}


PROBAS, KALSHI = {}, {}

# ================================================================ registre

SOURCES, INDIC = [], {}


def ind(cle, dev, nom, unite, famille, horizons, dec=2, var="abs", tr=None, freq="J", prive=False, f=1.0):
    """var : « abs » (différence) ou « pct ». tr : « ga » (glissement annuel), « diff » (variation mensuelle),
    « mois » (variation mensuelle en %), « ecart10 » (écart à la moyenne de dix ans, en %).
    Une statistique mensuelle n'est rattachée aux échéances courtes que pendant les trois jours qui suivent
    l'apparition d'une nouvelle valeur (drapeau « neuf »)."""
    if freq in ("M", "T", "A") and cle != "gdpnow":
        horizons = [h for h in horizons if h not in J]
    INDIC[cle] = {"dev": dev if isinstance(dev, list) else [dev], "nom": nom, "u": unite, "fam": famille, "h": horizons,
                  "dec": dec, "var": var, "tr": tr, "freq": freq, "prive": prive, "f": f}


def src(id_, nom, page, url, lecteur, params, freq):
    SOURCES.append({"id": id_, "nom": nom, "page": page, "url": url, "lecteur": lecteur, "params": params, "freq": freq})


def fred(code, cle, *a, **k):
    ind(cle, *a, **k)
    src(f"fred_{code}", f"FRED {code}", f"https://fred.stlouisfed.org/series/{code}",
        f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={code}&cosd={DEBUT.isoformat()}", l_fred,
        {"cle": cle, "freq": INDIC[cle]["freq"]}, INDIC[cle]["freq"])


TOUS = DEVISES
# --- Taux : 2 et 10 ans (quotidien), 3 mois (mensuel, les 8 pays)
for d in TOUS:
    ind(f"taux2_{d}", d, "Rendement souverain à 2 ans", "%", "taux2", J + M)
    ind(f"taux10_{d}", d, "Rendement souverain à 10 ans", "%", "taux10", M + L)
fred("DGS2", "taux2_USD", "USD", "Rendement souverain à 2 ans", "%", "taux2", J + M)
fred("DGS10", "taux10_USD", "USD", "Rendement souverain à 10 ans", "%", "taux10", M + L)
for d, nom, page in (("EUR", "BCE, courbe des taux AAA", "https://data.ecb.europa.eu/"),
                     ("JPY", "Ministère des Finances du Japon, rendements", "https://www.mof.go.jp/english/policy/jgbs/"),
                     ("CAD", "Banque du Canada, rendements", "https://www.bankofcanada.ca/valet/docs"),
                     ("AUD", "RBA, rendements", "https://www.rba.gov.au/statistics/tables/"), ("CHF", "BNS, rendements", "https://data.snb.ch/")):
    # La RBA et la BNS publient avec retard : la valeur est gardée avec sa vraie date. NZD : la RBNZ refuse les robots.
    src(f"rendements_{d}", nom, page, "", l_valeur, {"dev": d, "age": {"AUD": 20, "CHF": 45}.get(d, 10)}, "J")
INDIC["taux2_CHF"]["h"] = M          # un rendement vieux de plusieurs semaines ne porte pas une échéance courte
src("boe_courbes", "Banque d'Angleterre, courbe des gilts", "https://www.bankofengland.co.uk/statistics/yield-curves",
    BOE_DERNIER, l_boe_courbes, {}, "J")
ind("ois1_GBP", "GBP", "Taux OIS à 1 an (SONIA)", "%", "ois", J + M)
src("boe_ois", "Banque d'Angleterre, courbe OIS", "https://www.bankofengland.co.uk/statistics/yield-curves",
    BOE_DERNIER, l_boe_ois, {}, "J")
ind("taux3m_EUR", "EUR", "Taux interbancaire à 3 mois", "%", "taux3m", M + L, freq="M")      # séries arrêtées sur FRED en janvier 2026
ind("taux3m_GBP", "GBP", "Taux interbancaire à 3 mois", "%", "taux3m", M + L, freq="M")
src("bce_euribor", "BCE, Euribor 3 mois", "https://data.ecb.europa.eu/",
    f"https://data-api.ecb.europa.eu/service/data/FM/M.U2.EUR.RT.MM.EURIBOR3MD_.HSTA?format=csvdata&startPeriod={AUJ.year - 10}-01", l_ecb,
    {"cle": "taux3m_EUR", "freq": "M"}, "M")
for d, c in {"USD": "US", "JPY": "JP", "CHF": "CH", "CAD": "CA", "AUD": "AU", "NZD": "NZ"}.items():
    fred(f"IR3TIB01{c}M156N", f"taux3m_{d}", d, "Taux interbancaire à 3 mois", "%", "taux3m", M + L, freq="M")
fred("IRLTLT01NZM156N", "taux10_NZD", "NZD", "Rendement souverain à 10 ans (moyenne du mois)", "%", "taux10", M + L, freq="M")
for d in TOUS:
    ind(f"directeur_{d}", d, "Taux directeur", "%", "directeur", M + L)
src("bis_directeurs", "BRI, taux directeurs", "https://data.bis.org/topics/CBPOL",
    f"https://stats.bis.org/api/v1/data/WS_CBPOL/D.US+XM+GB+JP+CH+CA+AU+NZ/all?startPeriod={AUJ.year - 10}-01-01&format=csv",
    l_bis, {"fam": "directeur", "secours": ["https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip"]}, "J")

# Séries comparables : la source nationale passe en premier, l'OCDE complète les pays manquants.
Z = {"USA": "USD", "EA21": "EUR", "EA20": "EUR", "GBR": "GBP", "JPN": "JPY", "CHE": "CHF", "CAN": "CAD", "AUS": "AUD", "NZL": "NZD"}
for d in TOUS:
    ind(f"infl_{d}", d, "Inflation totale, sur un an", "%", "infl", M + L, dec=1, freq="M")
    ind(f"core_{d}", d, "Inflation sous-jacente, sur un an", "%", "core", M + L, dec=1, freq="M")
    ind(f"chom_{d}", d, "Taux de chômage", "%", "chom", M + L, dec=1, freq="M")
    ind(f"ent_{d}", d, "Confiance des entreprises, OCDE", "", "ent", M + L, freq="M")
    ind(f"men_{d}", d, "Confiance des ménages, OCDE", "", "men", M + L, freq="M")
    ind(f"cli_{d}", d, "Indicateur avancé, OCDE", "", "cli", M + L, freq="M")
ind("cli_CHN", ["AUD", "NZD"], "Indicateur avancé de la Chine, OCDE", "", "croissance", M + L, freq="M")

# --- États-Unis
fred("CPIAUCSL", "infl_USD", "USD", "Inflation totale, sur un an", "%", "infl", M + L, dec=1, tr="ga", freq="M")
fred("UNRATE", "chom_USD", "USD", "Taux de chômage", "%", "chom", M + L, dec=1, freq="M")
fred("DFII10", "reel10_USD", "USD", "Taux réel à 10 ans (TIPS)", "%", "taux", M + L)
fred("T10Y2Y", "pente_USD", "USD", "Pente 10 ans moins 2 ans", "pt", "taux", M + L)
fred("T5YIFR", "infl5y5y_USD", "USD", "Inflation anticipée 5 ans dans 5 ans", "%", "inflation", M + L)
fred("THREEFYTP10", "prime_USD", "USD", "Prime de terme à 10 ans", "%", "taux", M + L)
fred("SOFR", "sofr_USD", "USD", "SOFR", "%", "taux", J + ["1m"])
fred("DTWEXBGS", "dollar_large", "USD", "Dollar pondéré, indice large de la Fed", "", "cours", M + L, var="pct")
fred("GDPNOW", "gdpnow", "USD", "Croissance estimée en temps réel, GDPNow", "%", "croissance", J + M, freq="T")
fred("ICSA", "icsa", "USD", "Inscriptions hebdomadaires au chômage", "milliers", "emploi", J + ["1m"], dec=0, freq="S", f=.001)
fred("CCSA", "ccsa", "USD", "Chômeurs indemnisés", "milliers", "emploi", M, dec=0, freq="S", f=.001)
fred("PAYEMS", "nfp", "USD", "Créations d'emplois du mois", "milliers", "emploi", J + M, dec=0, tr="diff", freq="M")
fred("CES0500000003", "salaires_USD", "USD", "Salaire horaire moyen, sur un an", "%", "emploi", J + M, dec=1, tr="ga", freq="M")
fred("JTSJOL", "jolts", "USD", "Postes à pourvoir", "millions", "emploi", M, freq="M", f=.001)
fred("CPILFESL", "core_USD", "USD", "Inflation sous-jacente, sur un an", "%", "core", M + L, dec=1, tr="ga", freq="M")
fred("PCEPILFE", "pce_USD", "USD", "Inflation sous-jacente PCE, sur un an", "%", "inflation", M + L, dec=1, tr="ga", freq="M")
fred("PPIFIS", "ppi_USD", "USD", "Prix à la production, sur un an", "%", "inflation", J + ["1m"], dec=1, tr="ga", freq="M")
fred("RSAFS", "ventes_USD", "USD", "Ventes au détail, sur un mois", "%", "croissance", J + ["1m"], dec=1, tr="mois", freq="M")
fred("INDPRO", "indpro_USD", "USD", "Production industrielle, sur un an", "%", "croissance", M, dec=1, tr="ga", freq="M")
fred("UMCSENT", "michigan", "USD", "Confiance des ménages, Michigan", "", "croissance", M, dec=1, freq="M")
fred("MICH", "michinfl", "USD", "Inflation attendue à 1 an, Michigan", "%", "inflation", M, dec=1, freq="M")
fred("CFNAI", "cfnai", "USD", "Activité nationale, Fed de Chicago", "", "croissance", M, freq="M")
fred("NFCI", "nfci", "USD", "Conditions financières, Fed de Chicago", "", "risque", J + M, freq="S")
fred("RECPROUSM156N", "recession", "USD", "Probabilité de récession lissée", "%", "croissance", L, dec=1, freq="M")
fred("BOPGSTB", "balance_USD", "USD", "Balance commerciale", "Md$", "externe", L, dec=1, freq="M", f=.001)
fred("WALCL", "bilan_fed", "USD", "Bilan de la Fed", "mille Md$", "liquidite", L, freq="S", f=1e-6)
# --- Risque, matières premières, incertitude (les séries sous licence restent hors de la page)
fred("BAMLH0A0HYM2", "highyield", ["AUD", "NZD", "CAD", "JPY", "CHF", "USD"], "Prime de risque du haut rendement américain", "pt", "risque", J + M, prive=True)
fred("SP500", "sp500", ["AUD", "NZD", "CAD", "JPY", "CHF", "USD"], "S&P 500", "", "risque", J + M, dec=0, var="pct", prive=True)
fred("DCOILBRENTEU", "brent", ["CAD", "JPY", "EUR", "GBP"], "Pétrole Brent", "$", "matieres", J + M, var="pct")
fred("DCOILWTICO", "wti", ["CAD", "USD"], "Pétrole WTI", "$", "matieres", J + M, var="pct")
fred("PNGASEUUSDM", "gaz_europe", ["EUR", "GBP"], "Gaz naturel européen", "$", "matieres", M + L, var="pct", freq="M")
fred("PIORECRUSDM", "fer", "AUD", "Minerai de fer", "$", "matieres", M + L, dec=1, var="pct", freq="M")
fred("PCOPPUSDM", "cuivre", ["AUD", "CAD"], "Cuivre", "$", "matieres", M + L, dec=0, var="pct", freq="M")
fred("USEPUINDXD", "incertitude", ["USD"], "Incertitude de politique économique", "", "risque", ["1s", "2s"] + M, dec=0)
ind("vix", TOUS, "VIX", "", "risque", J + M, dec=1, prive=True)
src("cboe_vix", "CBOE, VIX", "https://www.cboe.com/tradable_products/vix/vix_historical_data/",
    "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv", l_vix, {}, "J")
ind("stress_ofr", TOUS, "Stress financier mondial, OFR", "", "risque", J + M)
src("ofr_fsi", "OFR, indice de stress financier", "https://www.financialresearch.gov/financial-stress-index/",
    "https://www.financialresearch.gov/financial-stress-index/data/fsi.csv", l_ofr, {}, "J")
ind("ciss", ["EUR", "CHF"], "Stress systémique en zone euro, CISS", "", "risque", ["1s", "2s"] + M, dec=3)
src("bce_ciss", "BCE, indice CISS", "https://data.ecb.europa.eu/data/datasets/CISS",
    f"https://data-api.ecb.europa.eu/service/data/CISS/D.U2.Z0Z.4F.EC.SS_CIN.IDX?format=csvdata&startPeriod={AUJ.year - 5}",
    l_ecb, {"cle": "ciss"}, "J")
ind("gpr", ["USD", "JPY", "CHF", "CAD"], "Risque géopolitique, moyenne 7 jours", "", "risque", J + M, dec=0)
src("gpr", "Caldara et Iacoviello, risque géopolitique", "https://www.matteoiacoviello.com/gpr.htm",
    "https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent.xls", l_gpr, {}, "S")
ind("ormuz", ["CAD", "JPY"], "Navires par jour dans le détroit d'Ormuz, moyenne 7 jours", "", "matieres", J + ["1m"], dec=0)
src("portwatch", "FMI PortWatch, détroit d'Ormuz", "https://portwatch.imf.org/",
    "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Chokepoints_Data/FeatureServer/0/query?"
    + urllib.parse.urlencode({"where": "portname='Strait of Hormuz'", "outFields": "date,n_total", "orderByFields": "date DESC",
                              "resultRecordCount": 800, "f": "json"}), l_ormuz, {}, "S")
for cle, dev, nom, q in (("media_ormuz", ["CAD", "JPY"], "Attention des médias : détroit d'Ormuz", '"strait of hormuz"'),
                         ("media_douane", ["CAD", "EUR", "CHF"], "Attention des médias : droits de douane", '(tariff OR tariffs) trump'),
                         ("media_interv", ["JPY"], "Attention des médias : intervention sur le yen", '"yen intervention"')):
    ind(cle, dev, nom, "% des articles", "risque", J, dec=3)
    src(f"gdelt_{cle}", f"GDELT, {nom.split(' : ')[1]}", "https://www.gdeltproject.org/",
        "https://api.gdeltproject.org/api/v2/doc/doc?" + urllib.parse.urlencode({"query": q, "mode": "timelinevol", "timespan": "3m", "format": "json"}),
        l_gdelt, {"cle": cle}, "J")

# --- Zone euro
ind("hicpserv_EUR", "EUR", "Inflation des services, sur un an", "%", "inflation", M, dec=1, freq="M")
src("eurostat_ipch", "Eurostat, IPCH", "https://ec.europa.eu/eurostat/databrowser/view/prc_hicp_minr",
    "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_minr?format=JSON&lang=EN&geo=EA&unit=RCH_A"
    f"&sinceTimePeriod={AUJ.year - 5}-01", l_eurostat,
    {"geos": ["EA"], "dim": "coicop18", "cles": {"infl_EUR": ["TOTAL"], "core_EUR": ["TOT_X_NRG_FOOD", "TOT_X_NRG_FOOD_NP"],
                                                  "hicpserv_EUR": ["SERV"]}}, "M")
ind("esi_EUR", "EUR", "Sentiment économique, Commission européenne", "", "croissance", M, dec=1, freq="M")
src("eurostat_esi", "Eurostat, sentiment économique", "https://ec.europa.eu/eurostat/databrowser/view/ei_bssi_m_r2",
    "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/ei_bssi_m_r2?format=JSON&lang=EN&indic=BS-ESI-I&s_adj=SA"
    f"&geo=EA21&geo=EA20&geo=EA19&sinceTimePeriod={AUJ.year - 5}-01", l_eurostat,
    {"geos": ["EA21", "EA20", "EA19"], "dim": "indic", "cles": {"esi_EUR": ["BS-ESI-I"]}}, "M")

for code, cle, nom in (("IT", "btp_EUR", "Écart de rendement à 10 ans, Italie moins Allemagne"), ("FR", "oat_EUR", "Écart de rendement à 10 ans, France moins Allemagne")):
    ind(cle, "EUR", nom, "pt", "risque", M + L, freq="M")
    src(f"fred_{cle}", f"FRED, {nom.split(', ')[1]} à 10 ans", "https://fred.stlouisfed.org/tags/series?t=10-year%3Beuro+area",
        f"https://fred.stlouisfed.org/graph/fredgraph.csv?id=IRLTLT01{code}M156N&cosd={DEBUT.isoformat()}", l_fred_ecart,
        {"cle": cle, "a": f"IRLTLT01{code}M156N", "b": "IRLTLT01DEM156N"}, "M")

# --- Royaume-Uni (ONS)
for code, theme, cle, nom, fam in (
        ("d7g7", "economy/inflationandpriceindices", "infl_GBP", "", "inflation"),
        ("dko8", "economy/inflationandpriceindices", "core_GBP", "", "inflation"),
        ("d7nn", "economy/inflationandpriceindices", "cpiserv_GBP", "Inflation des services, sur un an", "inflation"),
        ("mgsx", "employmentandlabourmarket/peoplenotinwork/unemployment", "chom_GBP", "", "emploi"),
        ("kai9", "employmentandlabourmarket/peopleinwork/earningsandworkinghours", "salaires_GBP", "Salaires réguliers, sur un an", "emploi")):
    if nom:
        ind(cle, "GBP", nom, "%", fam, M, dec=1, freq="M")
    src(f"ons_{code}", f"ONS {code.upper()}", f"https://www.ons.gov.uk/{theme}/timeseries/{code}",
        f"https://www.ons.gov.uk/{theme}/timeseries/{code}/{'mm23' if fam == 'inflation' else 'lms'}/data", l_ons, {"cle": cle}, "M")

# --- Japon
ind("flux_dette_JPY", "JPY", "Achats nets d'obligations étrangères par le Japon, 4 semaines", "Md¥", "externe", ["2s"] + M, dec=0, freq="S")
ind("flux_actions_JPY", "JPY", "Achats nets d'actions étrangères par le Japon, 4 semaines", "Md¥", "externe", M, dec=0, freq="S")
src("mof_flux", "Ministère des Finances du Japon, flux hebdomadaires", "https://www.mof.go.jp/english/policy/international_policy/reference/itn_transactions_in_securities/index.htm",
    "https://www.mof.go.jp/policy/international_policy/reference/itn_transactions_in_securities/week.csv", l_mof_flux, {}, "S")
ind("usdjpy_tokyo", "JPY", "USD/JPY à 17 h à Tokyo", "", "cours", J, var="pct")
src("boj_change", "Banque du Japon, USD/JPY à Tokyo", "https://www.stat-search.boj.or.jp/index_en.html",
    f"https://www.stat-search.boj.or.jp/api/v1/getDataCode?format=json&lang=en&db=FM08&code=FXERD04&startDate={AUJ.year - 1}01",
    l_boj, {"codes": {"FXERD04": "usdjpy_tokyo"}}, "J")
ind("tona", "JPY", "Taux au jour le jour", "%", "taux", M, dec=3)
src("boj_jj", "Banque du Japon, taux au jour le jour", "https://www.stat-search.boj.or.jp/index_en.html",
    f"https://www.stat-search.boj.or.jp/api/v1/getDataCode?format=json&lang=en&db=FM01&code=STRDCLUCON&startDate={AUJ.year - 2}01",
    l_boj, {"codes": {"STRDCLUCON": "tona"}}, "J")

# --- Suisse
ind("depots_CHF", "CHF", "Dépôts à vue à la BNS", "Md CHF", "externe", ["2s"] + M, dec=1, freq="S", f=.001)
src("bns_depots", "BNS, dépôts à vue", "https://data.snb.ch/en/topics/snb/cube/snbgwdzid",
    "https://data.snb.ch/api/cube/snbgwdzid/data/csv/en", l_snb, {"codes": {"depots_CHF": "TG"}}, "S")

# --- Canada
for code, cle, nom, fam, h, fr, k in (("CPI_TRIM", "cpitrim_CAD", "Inflation tronquée, sur un an", "inflation", J + M, "M", {}),
                                      ("CPI_MEDIAN", "cpimed_CAD", "Inflation médiane, sur un an", "inflation", J + M, "M", {}),
                                      ("W.BCPI", "bcpi", "Indice des matières premières de la BoC", "matieres", ["2s"] + M + L, "S", {"var": "pct"})):
    ind(cle, "CAD", nom, "%" if fam == "inflation" else "", fam, h, dec=1, freq=fr, **k)
    src(f"boc_{code}", f"Banque du Canada {code}", "https://www.bankofcanada.ca/valet/docs",
        f"https://www.bankofcanada.ca/valet/observations/{code}/json?start_date={AUJ.year - 6}-01-01", l_valet,
        {"code": code, "cle": cle, "freq": fr}, fr)

# --- Australie
ind("cpitrim_AUD", "AUD", "Inflation tronquée, sur un an", "%", "inflation", M, dec=1, freq="T")
src("rba_g1", "RBA, tableau G1 (inflation)", "https://www.rba.gov.au/statistics/tables/", "https://www.rba.gov.au/statistics/tables/csv/g1-data.csv",
    l_rba, {"freq": "T", "cols": {"infl_AUD": r"^consumer price index; year-ended|year-ended inflation$|all groups.*year-ended",
                                   "cpitrim_AUD": r"trimmed mean.*year-ended|year-ended.*trimmed mean"}}, "T")
src("rba_h5", "RBA, tableau H5 (emploi)", "https://www.rba.gov.au/statistics/tables/", "https://www.rba.gov.au/statistics/tables/csv/h5-data.csv",
    l_rba, {"freq": "M", "cols": {"chom_AUD": r"^unemployment rate"}}, "M")
ind("rba_matieres", "AUD", "Indice des matières premières de la RBA, en DTS", "", "matieres", M + L, dec=1, var="pct", freq="M")
src("rba_i2", "RBA, tableau I2 (matières premières)", "https://www.rba.gov.au/statistics/tables/", "https://www.rba.gov.au/statistics/tables/csv/i2-data.csv",
    l_rba, {"freq": "M", "cols": {"rba_matieres": r"(commodity prices|all items).*sdr"}}, "M")

# --- Comparaison entre pays (OCDE, BRI, FMI)
OCDE = "https://sdmx.oecd.org/public/rest/data/"
ZL = "USA+EA20+GBR+JPN+CHE+CAN+AUS+NZL"
src("ocde_prix", "OCDE, prix à la consommation", "https://data-explorer.oecd.org/",
    f"{OCDE}OECD.SDD.TPS,DSD_PRICES@DF_PRICES_ALL,/{ZL}.M+Q.N.CPI.PA._T+_TXCP01_NRG.N.GY?startPeriod={AUJ.year - 6}&dimensionAtObservation=AllDimensions&format=csvfile",
    l_ocde, {"par": "EXPENDITURE", "zones": Z, "familles": {"_T": "infl", "_TXCP01_NRG": "core"}}, "M")
src("ocde_chomage", "OCDE, chômage", "https://data-explorer.oecd.org/",
    f"{OCDE}OECD.SDD.TPS,DSD_LFS@DF_IALFS_UNE_M,/{ZL}..PT_LF_SUB._Z.Y._T.Y_GE15..M?startPeriod={AUJ.year - 6}&dimensionAtObservation=AllDimensions&format=csvfile",
    l_ocde, {"par": None, "zones": Z, "familles": {"": "chom"}}, "M")
src("ocde_taux3m", "OCDE, taux à 3 mois", "https://data-explorer.oecd.org/",
    f"{OCDE}OECD.SDD.STES,DSD_STES@DF_FINMARK,/{ZL}.M.IR3TIB......?startPeriod={AUJ.year - 6}&dimensionAtObservation=AllDimensions&format=csvfile",
    l_ocde, {"par": "MEASURE", "zones": Z, "familles": {"IR3TIB": "taux3m"}}, "M")
src("ocde_avances", "OCDE, indicateurs avancés et confiance", "https://data-explorer.oecd.org/",
    f"{OCDE}OECD.SDD.STES,DSD_STES@DF_CLI,/{ZL}+G4E+CHN.M.LI+BCICP+CCICP...AA...H?startPeriod={AUJ.year - 6}&dimensionAtObservation=AllDimensions&format=csvfile",
    l_ocde, {"par": "MEASURE", "zones": {**Z, "G4E": "EUR", "CHN": "CHN"}, "familles": {"LI": "cli", "BCICP": "ent", "CCICP": "men"}}, "M")
for d, c in {"USD": "US", "EUR": "XM", "GBP": "GB", "JPY": "JP", "CHF": "CH", "CAD": "CA", "AUD": "AU", "NZD": "NZ"}.items():
    fred(f"RB{c}BIS", f"reer_{d}", d, "Taux de change réel, écart à la moyenne de dix ans", "%", "reer", L, dec=1, tr="ecart10", freq="M")
FMI = {"USA": "USD", "EURO": "EUR", "GBR": "GBP", "JPN": "JPY", "CHE": "CHF", "CAN": "CAD", "AUS": "AUD", "NZL": "NZD"}
for code, fam, nom, u in (("NGDP_RPCH", "pib", "Croissance prévue par le FMI", "%"), ("PCPIPCH", "inflfmi", "Inflation prévue par le FMI", "%"),
                          ("BCA_NGDPD", "courant", "Balance courante prévue par le FMI", "% du PIB"),
                          ("GGXCNL_NGDP", "budget", "Solde budgétaire prévu par le FMI", "% du PIB")):
    for d in TOUS:
        ind(f"{fam}_{d}", d, nom, u, fam, L, dec=1, freq="A")
    src(f"fmi_{code}", f"FMI, {nom.lower()}", "https://www.imf.org/external/datamapper",
        f"https://www.imf.org/external/datamapper/api/v1/{code}", l_fmi, {"ind": code, "fam": fam, "zones": FMI}, "A")
for d in TOUS:
    ind(f"ppa_{d}", d, "Écart à la parité de pouvoir d'achat face au panier", "%", "ppa", ["1a"], dec=0, freq="A")
src("fmi_PPPEX", "FMI, parités de pouvoir d'achat", "https://www.imf.org/external/datamapper",
    "https://www.imf.org/external/datamapper/api/v1/PPPEX", l_fmi,
    {"ind": "PPPEX", "fam": "_ppp", "zones": {**{k: v for k, v in FMI.items() if k != "EURO"}, "DEU": "DEU", "FRA": "FRA", "ITA": "ITA", "ESP": "ESP"}}, "A")
for d in TOUS:
    ind(f"position_{d}", d, "Position nette des fonds spéculatifs", "% de l'intérêt ouvert", "positions", ["1s", "2s"] + M, dec=1, freq="S")
src("cftc", "CFTC, Traders in Financial Futures", "https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm",
    "https://publicreporting.cftc.gov/resource/gpe5-46if.json", l_cftc, {}, "S")
# --- Probabilités de réunion
for d, (b, q, _) in BANQUES.items():
    src(f"polymarket_{d}", f"Polymarket, décisions de la {b}", "https://polymarket.com/",
        "https://gamma-api.polymarket.com/public-search?" + urllib.parse.urlencode({"q": q, "limit_per_type": 20, "events_status": "active"}),
        l_polymarket, {"dev": d, "secours": ["https://gamma-api.polymarket.com/public-search?" + urllib.parse.urlencode(
            {"q": q.replace(" decision in", " interest rate"), "limit_per_type": 30, "events_status": "active"})]}, "J")
src("kalshi_USD", "Kalshi, décisions de la Fed", "https://kalshi.com/",
    "https://external-api.kalshi.com/trade-api/v2/markets?series_ticker=KXFEDDECISION&status=open&limit=200", l_kalshi, {"dev": "USD"}, "J")

COMPARABLES = {"taux2", "taux10", "taux3m", "directeur", "infl", "core", "chom", "ent", "men", "cli", "reer", "pib", "inflfmi", "courant", "budget", "ppa"}
MOYENNE = {f for f in COMPARABLES if f not in ("ent", "men", "cli")}

# ---------------------------------------------------------------- fils d'actualité (lus par Claude, jamais recopiés sur la page)
FILS = [("FinancialJuice", "https://www.financialjuice.com/feed.ashx?xy=rss"), ("investingLive", "https://investinglive.com/feed/"),
        ("ActionForex", "https://www.actionforex.com/feed/"), ("Fed", "https://www.federalreserve.gov/feeds/press_all.xml"),
        ("Fed, discours", "https://www.federalreserve.gov/feeds/speeches.xml"), ("BCE", "https://www.ecb.europa.eu/rss/press.html"),
        ("BoE", "https://www.bankofengland.co.uk/rss/news"), ("BoE, discours", "https://www.bankofengland.co.uk/rss/speeches"),
        ("BoJ", "https://www.boj.or.jp/en/rss/whatsnew.xml"), ("BNS", "https://www.snb.ch/public/en/rss/pressrel"),
        ("BoC", "https://www.bankofcanada.ca/content_type/press-releases/feed/"), ("BoC, discours", "https://www.bankofcanada.ca/content_type/speeches/feed/"),
        ("RBA", "https://www.rba.gov.au/rss/rss-cb-media-releases.xml"), ("RBA, discours", "https://www.rba.gov.au/rss/rss-cb-speeches.xml"),
        ("RBNZ", "https://www.rbnz.govt.nz/feeds/news"),
        ("BEA", "https://apps.bea.gov/rss/rss.xml"),
        ("Eurostat", "https://ec.europa.eu/eurostat/api/dissemination/catalogue/rss/en/statistics-update.rss"),
        ("BRI, discours", "https://www.bis.org/doclist/cbspeeches.rss")]


# ================================================================ calculs

def transformer(s, tr):
    k = sorted(s)
    if tr == "diff":
        return {b: s[b] - s[a] for a, b in zip(k, k[1:])}
    if tr == "mois":
        return {b: (s[b] / s[a] - 1) * 100 for a, b in zip(k, k[1:]) if s[a]}
    if tr == "ga":
        return {d: (s[d] / s[fin_mois(d.year - 1, d.month)] - 1) * 100 for d in k if s.get(fin_mois(d.year - 1, d.month))}
    if tr == "ecart10":
        res = {}
        for i, d in enumerate(k):
            f = [s[x] for x in k[max(0, i - 119):i + 1]]
            if len(f) >= 60:
                res[d] = (s[d] / (sum(f) / len(f)) - 1) * 100
        return res
    return s


def a_la_date(k, s, d):
    """Dernière valeur connue à la date d (k : dates triées)."""
    lo, hi = 0, len(k)
    while lo < hi:
        mi = (lo + hi) // 2
        lo, hi = (mi + 1, hi) if k[mi] <= d else (lo, mi)
    return s[k[lo - 1]] if lo else None


def resumer(cle, s):
    """Valeur, date, variations, centile sur cinq ans et tracé d'une série."""
    m = INDIC[cle]
    s = {d: v * m["f"] for d, v in transformer(s, m["tr"]).items()}
    if m["freq"] == "A":                     # prévision annuelle : l'année qui compte dans six mois
        an = dt.date((AUJ + dt.timedelta(days=183)).year, 12, 31)
        if an not in s:
            an = max((d for d in s if d <= an), default=None)
        if an is None:
            return None
        k = [d for d in sorted(s) if an.year - 6 <= d.year <= an.year]
        return {"v": s[an], "date": an.isoformat(), "age": 0, "c": {}, "p": None, "sp": [round(s[d], 3) for d in k], "an": an.year}
    s = {d: v for d, v in s.items() if d <= AUJ + dt.timedelta(days=100)}
    if not s:
        return None
    k = sorted(s)
    der, v = k[-1], s[k[-1]]
    age = max(0, (AUJ - der).days)
    ecarts = sorted((b - a).days for a, b in zip(k[-9:], k[-8:]))
    pas = ecarts[len(ecarts) // 2] if ecarts else 1       # espacement réel : une série peut être trimestrielle dans un seul pays
    c = {}
    for nom, n in FENETRES.items():
        if n < pas - 3 or k[0] > der - dt.timedelta(days=n + pas):
            continue
        a = a_la_date(k, s, der - dt.timedelta(days=n))
        if a is not None:
            c[nom] = (v / a - 1) * 100 if m["var"] == "pct" and a else v - a
    cinq = [s[d] for d in k if d >= der - dt.timedelta(days=1826)]
    p = round(100 * sum(x <= v for x in cinq) / len(cinq)) if len(cinq) >= 12 and (der - k[0]).days >= 1000 else None
    portee = 100 if pas <= 4 else 370 if pas <= 15 else 1100 if pas <= 45 else 1900
    trace = [s[d] for d in k if d >= der - dt.timedelta(days=portee)]
    saut = max(1, math.ceil(len(trace) / 45))
    trace = trace[::-1][::saut][::-1]
    return {"v": v, "date": der.isoformat(), "age": age, "c": c, "p": p, "sp": [float(f"{x:.4g}") for x in trace]}


def corriges():
    """Le registre, avec les corrections d'adresse de sources_corrections.json."""
    cor = lire_json("sources_corrections.json", {}) or {}
    for s in SOURCES:
        c = cor.get(s["id"])
        if isinstance(c, dict):
            s = {**s, "url": c.get("url", s["url"]), "params": {**s["params"], **(c.get("params") or {})}}
        yield s


def executer(s):
    t0 = time.time()
    try:
        for n, url in enumerate([s["url"], *s["params"].get("secours", [])]):
            try:
                series = s["lecteur"](url, s["params"])
                break
            except Exception:  # noqa: BLE001
                if n == len(s["params"].get("secours", [])):
                    raise
        series = {k: {d: v for d, v in x.items() if d and v is not None} for k, x in series.items()}
        if s["lecteur"] not in (l_polymarket, l_kalshi):
            series = {k: x for k, x in series.items() if x}
            if not series:
                raise RuntimeError("réponse reçue mais aucune donnée lisible")
            recent = max(max(x) for x in series.values())
            if (AUJ - recent).days > s["params"].get("age", AGE_MAX[s["freq"]]):
                raise RuntimeError(f"dernière donnée trop ancienne ({recent.isoformat()})")
        else:
            recent = AUJ
        return s, series, {"ok": True, "date": recent.isoformat(), "n": len(series) or 1, "duree": round(time.time() - t0, 1)}
    except Exception as e:  # noqa: BLE001 : une source en panne ne doit jamais arrêter les autres
        return s, {}, {"ok": False, "err": f"{type(e).__name__ + ' ' if not isinstance(e, RuntimeError) else ''}{e}"[:300], "duree": round(time.time() - t0, 1)}


def tout_executer(ids=()):
    res = []
    with cf.ThreadPoolExecutor(10) as ex:
        for s, series, etat in ex.map(executer, [s for s in corriges() if not ids or s["id"] in ids]):
            res.append((s, series, etat))
            print(f"{'ok ' if etat['ok'] else 'NON'} {s['id']:<22} {etat.get('date') or etat.get('err')}", file=sys.stderr)
    return res


def noter_etat(res):
    ancien = lire_json("sources_etat.json", {}) or {}
    for s, _, e in res:
        a = ancien.get(s["id"], {})
        ancien[s["id"]] = {"nom": s["nom"], "ok": e["ok"], "derniere_reussite": AUJ.isoformat() if e["ok"] else a.get("derniere_reussite"),
                           "echecs_de_suite": 0 if e["ok"] else a.get("echecs_de_suite", 0) + 1, **({} if e["ok"] else {"erreur": e["err"]})}
    ecrire_json("sources_etat.json", ancien)
    return ancien


def cmd_tester(ids=()):
    inconnus = set(ids) - {s["id"] for s in SOURCES}
    if inconnus:
        sys.exit(f"source(s) inconnue(s) : {', '.join(sorted(inconnus))}")
    res = tout_executer(ids)
    noter_etat(res)
    ko = [(s, e) for s, _, e in res if not e["ok"]]
    print(f"\n{len(res) - len(ko)} source(s) sur {len(res)} répondent.")
    for s, e in ko:
        print(f"- {s['id']} ({s['nom']}) : {e['err']}\n    adresse : {s['url'] or 'voir valeur.py'}\n    page : {s['page']}")


def lire_csv(nom):
    try:
        with open(chemin(nom), newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        return []


def ecrire_csv(nom, cols, lignes):
    with open(chemin(nom + ".tmp"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(lignes)
    os.replace(chemin(nom + ".tmp"), chemin(nom))


def garder_probabilites():
    """Relevé du jour, une ligne par banque, réunion et issue : c'est lui qui permet « il y a une semaine »."""
    cols = ["date", "devise", "banque", "reunion", "issue", "probabilite", "attendu_pb", "volume", "source"]
    auj = AUJ.isoformat()
    neuves = [{"date": auj, "devise": d, "banque": x["banque"], "reunion": r["reunion"], "issue": i["issue"], "probabilite": i["p"],
               "attendu_pb": r["attendu_pb"], "volume": r["volume"], "source": x["source"]}
              for d, x in PROBAS.items() for r in x["reunions"] for i in r["issues"]]
    if neuves:
        ecrire_csv("probabilites.csv", cols, [l for l in lire_csv("probabilites.csv") if l["date"] != auj or l["devise"] not in PROBAS] + neuves)


def pricing():
    """Points de base attendus, cumulés réunion après réunion, à 3 et 6 mois ; et il y a une semaine, si relevé."""
    histo = lire_csv("probabilites.csv")
    jours = sorted({l["date"] for l in histo})
    ref = next((j for j in reversed(jours) if 5 <= (AUJ - dt.date.fromisoformat(j)).days <= 10), None)
    res = {}
    for d, x in PROBAS.items():
        cumul, etapes = 0.0, []
        for r in x["reunions"]:
            cumul += r["attendu_pb"]
            etapes.append({"reunion": r["reunion"], "pb": r["attendu_pb"], "cumul": round(cumul, 1), "peu_liquide": r["volume"] < VOLUME_MINI})
        avant = {}
        if ref:
            for l in histo:
                if l["date"] == ref and l["devise"] == d:
                    avant[l["reunion"]] = nombre(l["attendu_pb"]) or 0
        jusque = lambda n: [e for e in etapes if e["reunion"] <= (AUJ + dt.timedelta(days=n)).isoformat()]  # noqa: E731
        res[d] = {"etapes": etapes}
        for nom, n in (("3m", 95), ("6m", 190)):
            e = jusque(n)
            if e and etapes[-1]["reunion"] >= (AUJ + dt.timedelta(days=n - 50)).isoformat():
                res[d][nom] = e[-1]["cumul"]
                if avant and all(y["reunion"] in avant for y in e):
                    res[d][nom + "_avant"] = round(sum(avant[y["reunion"]] for y in e), 1)
    return res


def cours_bce():
    """{devise: {date: valeur en dollars}} depuis les fixings BCE (déjà lus par valeur.py)."""
    import valeur
    try:
        h = valeur.bce_historique(AUJ - dt.timedelta(days=400))
    except Exception as e:  # noqa: BLE001
        print(f"  (fixings BCE : {e})", file=sys.stderr)
        return {}
    res = {d: {j: v[d] for j, v in h.items() if v.get(d)} for d in DEVISES if d != "USD"}
    res["USD"] = {j: 1.0 for j in h}
    return res


def cmd_collecter():
    res = tout_executer()
    etat = noter_etat(res)
    garder_probabilites()
    brut, origine = {}, {}
    for s, series, _ in res:
        for cle, x in series.items():
            if cle not in brut or max(x) > max(brut[cle]):
                brut[cle], origine[cle] = x, s
    cours = cours_bce()
    # Parité de pouvoir d'achat : cours du marché contre taux PPA, puis écart à la moyenne des autres devises
    ppp = {k[5:]: v for k, v in brut.items() if k.startswith("_ppp_")}
    if ppp and cours:
        an = max(d for d in next(iter(ppp.values())) if d.year <= AUJ.year)
        zone = [ppp[p][an] for p in ("DEU", "FRA", "ITA", "ESP") if p in ppp and an in ppp[p]]
        taux = {d: ppp[d][an] for d in DEVISES if d in ppp and an in ppp[d]}
        if zone:
            taux["EUR"] = sum(zone) / len(zone)
        ln = {d: math.log(cours[d][max(cours[d])] * t) for d, t in taux.items() if cours.get(d)}
        if len(ln) == 8:
            for d in ln:
                brut[f"ppa_{d}"] = {dt.date((AUJ + dt.timedelta(days=183)).year, 12, 31): (math.exp(ln[d] - sum(v for o, v in ln.items() if o != d) / 7) - 1) * 100}
                origine[f"ppa_{d}"] = next(s for s in SOURCES if s["id"] == "fmi_PPPEX")
    ind_ = {}
    for cle, x in brut.items():
        if cle in INDIC:
            r = resumer(cle, x)
            if r and r["age"] <= origine[cle]["params"].get("age", AGE_MAX[INDIC[cle]["freq"]]):
                ind_[cle] = r
    # Source en panne aujourd'hui : la dernière valeur affichée reste, avec sa vraie date, tant qu'elle n'est pas périmée
    for cle, x in ((lire_json(os.path.join("site", "donnees.json"), {}) or {}).get("series") or {}).items():
        if cle in INDIC and cle not in ind_ and x.get("j") and (AUJ - date_de(x["j"])).days <= AGE_MAX[INDIC[cle]["freq"]]:
            ind_[cle] = {"v": x["v"], "date": x["j"], "age": max(0, (AUJ - date_de(x["j"])).days), "c": {k: v for k, v in x["c"].items() if v is not None},
                         "p": x["p"], "sp": x["sp"], "reprise": True}
            origine[cle] = {"nom": x["s"], "page": x["l"]}
    # Rang et écart à la moyenne des 7 autres pour les séries comparables
    for fam in COMPARABLES:
        g = {d: ind_[f"{fam}_{d}"] for d in DEVISES if f"{fam}_{d}" in ind_}
        if len(g) < 5:
            continue
        for d, r in g.items():
            r["rang"], r["sur"] = 1 + sum(o["v"] > r["v"] + 1e-9 for o in g.values()), len(g)
            if fam in MOYENNE:
                r["ecart"] = r["v"] - sum(o["v"] for x, o in g.items() if x != d) / (len(g) - 1)
    pr = pricing()
    # Registre des valeurs vues, au jour où elles ont été vues (une série révisée garde ses versions)
    vues = lire_csv("indicateurs.csv")
    derniere, premiere = {l["cle"]: l for l in vues}, {}
    for l in vues:
        premiere.setdefault(l["cle"], l["vu_le"])
    for cle, r in sorted(ind_.items()):
        v, x = f"{r['v']:.6g}", derniere.get(cle)
        if not x or (x["date"], x["valeur"]) != (r["date"], v):
            x = {"vu_le": AUJ.isoformat(), "cle": cle, "date": r["date"], "valeur": v}
            vues.append(x)
        # « neuf » : une nouvelle période, vue il y a trois jours au plus (jamais au tout premier relevé)
        r["neuf"] = (INDIC[cle]["freq"] in ("S", "M", "T") and premiere.get(cle, x["vu_le"]) < x["vu_le"]
                     and (AUJ - dt.date.fromisoformat(x["vu_le"])).days <= 3
                     and not any(l["cle"] == cle and l["date"] == r["date"] and l is not x for l in vues))
    ecrire_csv("indicateurs.csv", ["vu_le", "cle", "date", "valeur"], vues)
    ecrire_json(os.path.join("donnees", "indicateurs.json"), {"le": AUJ.isoformat(), "indicateurs": {c: {**INDIC[c], **r, "source": origine[c]["nom"]} for c, r in ind_.items()},
                                                             "probabilites": PROBAS, "kalshi": KALSHI, "pricing": pr})
    ecrire_site(ind_, origine, etat, pr)
    ecrire_fiches(ind_, origine, pr)
    mesurer(brut)
    ok = sum(1 for _, _, e in res if e["ok"])
    print(json.dumps({"sources_ok": ok, "sources": len(res), "indicateurs": len(ind_), "banques_pricees": sorted(PROBAS),
                      "en_echec": {s["id"]: e["err"] for s, _, e in res if not e["ok"]}}, ensure_ascii=False))


def mesurer(brut):
    """Séries utiles au score (donnees/series.json) et, une fois par semaine, les mesures rejouées sur dix ans (site/test.json).
    Rien ici ne doit pouvoir arrêter la collecte."""
    import mesures
    s = {c: {d: v * INDIC[c]["f"] for d, v in transformer(x, INDIC[c]["tr"]).items() if v is not None} for c, x in brut.items()
         if c in INDIC and INDIC[c]["freq"] != "A"}
    mesures.garder(s)
    ancien = lire_json(os.path.join("site", "test.json"), {}) or {}
    a_jour = ancien.get("le") and (AUJ - dt.date.fromisoformat(ancien["le"])).days < 7 and all("dev" in x for x in ancien["h"].values())
    try:
        import valeur
        cours = valeur.bce_historique(DEBUT + dt.timedelta(days=200))
        r = mesures.rejouer(s, cours)
        if len(r["dates"]) >= 100:
            with open(chemin("site", "passe.json"), "w", encoding="utf-8") as f:
                json.dump(r, f, separators=(",", ":"))
        if a_jour:
            return
        t = mesures.tester(s, cours)
        if t and t["h"]:
            ecrire_json(os.path.join("site", "test.json"), t)
    except Exception as e:  # noqa: BLE001 : le test est un plus, l'ancien reste affiché
        print(f"  (test des mesures : {type(e).__name__} {e})", file=sys.stderr)


def ecrire_site(ind_, origine, etat, pr):
    a = lambda x, n: None if x is None else float(f"{x:.{n}f}")  # noqa: E731
    series = {}
    for c, r in ind_.items():
        m = INDIC[c]
        if m["prive"]:
            continue
        n = m["dec"] + 1
        series[c] = {"d": m["dev"], "n": m["nom"] + (f" {r['an']}" if r.get("an") and m["fam"] != "ppa" else ""), "u": m["u"], "f": m["fam"], "k": m["dec"],
                     "h": J + [h for h in m["h"] if h not in J] if r.get("neuf") else m["h"], "w": 1 if r.get("neuf") else 0,
                     "v": a(r["v"], n), "j": None if r.get("an") or r["date"] > AUJ.isoformat() else r["date"], "c": {k: a(v, n) for k, v in r["c"].items()},
                     "pc": m["var"] == "pct", "p": r["p"], "r": [r["rang"], r["sur"]] if "rang" in r else None, "e": a(r.get("ecart"), n),
                     "sp": r["sp"], "s": origine[c]["nom"], "l": origine[c]["page"]}
    def quoi(s):                         # ce que mesure une série de FRED, dont le code seul ne dit rien
        m = INDIC.get(s["params"].get("cle")) if s["nom"].startswith("FRED ") else None
        return m and m["nom"] + (f", {m['dev'][0]}" if len(m["dev"]) == 1 and m["dev"][0] != "USD" else "")
    reg = [{"n": s["nom"], "i": quoi(s), "l": s["page"], "ok": bool(etat.get(s["id"], {}).get("ok")), "d": etat.get(s["id"], {}).get("derniere_reussite")} for s in SOURCES]
    probas = {d: {"banque": x["banque"], "source": x["source"], "reunions": x["reunions"][:6], "avant": semaine_avant(d)} for d, x in PROBAS.items()}
    os.makedirs(chemin("site"), exist_ok=True)
    with open(chemin("site", "donnees.json.tmp"), "w", encoding="utf-8") as f:
        json.dump({"maj": dt.datetime.now().astimezone().isoformat(timespec="minutes"), "series": series, "sources": reg, "probas": probas, "pricing": pr},
                  f, ensure_ascii=False, separators=(",", ":"))
    os.replace(chemin("site", "donnees.json.tmp"), chemin("site", "donnees.json"))


def semaine_avant(dev):
    """{réunion: {issue: probabilité}} relevé il y a 5 à 10 jours."""
    res, histo = {}, [l for l in lire_csv("probabilites.csv") if l["devise"] == dev]
    jours = sorted({l["date"] for l in histo if 5 <= (AUJ - dt.date.fromisoformat(l["date"])).days <= 10}, reverse=True)
    for l in histo:
        if jours and l["date"] == jours[0]:
            res.setdefault(l["reunion"], {})[l["issue"]] = nombre(l["probabilite"])
    return res


ORDRE_FAM = ["taux2", "taux10", "taux3m", "directeur", "ois", "taux", "infl", "core", "inflation", "chom", "emploi", "croissance", "ent", "men", "cli",
             "risque", "matieres", "positions", "externe", "liquidite", "reer", "ppa", "pib", "inflfmi", "courant", "budget", "cours"]


def ligne(c, r, origine):
    m = INDIC[c]
    n = lambda x, k=m["dec"], s=False: "" if x is None else f"{x:{'+' if s else ''}.{k}f}".replace(".", ",")  # noqa: E731
    u = " %" if m["var"] == "pct" else ""
    rang = f"{r['rang']}/{r['sur']}" if "rang" in r else ""
    ecart = n(r.get("ecart"), s=True) if "ecart" in r else ""
    vars_ = " | ".join(n(r["c"].get(w), 1 if u else m["dec"], True) + (u if w in r["c"] else "") for w in FENETRES)
    date = f"prévision {r['an']}" if r.get("an") else f"{r['date'][8:10]}/{r['date'][5:7]} ({r['age']} j)"
    return (f"| {c} | {m['nom']} | {n(r['v'])} {m['u']} | {date} | {vars_} | {'' if r['p'] is None else r['p']} | {rang} | {ecart} "
            f"| {', '.join(m['h'])} | {origine[c]['nom']}{' (en panne, dernière valeur connue)' if r.get('reprise') else ''} |")


def ecrire_fiches(ind_, origine, pr):
    os.makedirs(chemin("donnees", "fiches"), exist_ok=True)
    tete = ("| clé | indicateur | valeur | date (âge) | 1 sem. | 1 mois | 3 mois | 1 an | centile 5 ans | rang G8 | écart aux autres | échéances | source |\n"
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|\n")
    cle_tri = lambda c: (ORDRE_FAM.index(INDIC[c]["fam"]) if INDIC[c]["fam"] in ORDRE_FAM else 99, c)  # noqa: E731
    for dev in DEVISES:
        t = [f"# {dev} · données du {AUJ.strftime('%d/%m/%Y')}\n"]
        x = PROBAS.get(dev)
        if x:
            t.append(f"## Pricing des réunions ({x['banque']}, {x['source']})\n")
            for r, e in zip(x["reunions"], pr[dev]["etapes"]):
                t.append(f"- {r['reunion']} : " + ", ".join(f"{i['issue']} {i['p']:.0f} %" for i in r["issues"] if i["p"] >= 1)
                         + f" · attendu {r['attendu_pb']:+.0f} pb, cumulé {e['cumul']:+.0f} pb" + (" · **peu liquide**" if e["peu_liquide"] else ""))
            for h in ("3m", "6m"):
                if h in pr[dev]:
                    t.append(f"- Cumulé à {h} : {pr[dev][h]:+.0f} pb" + (f" (il y a une semaine : {pr[dev][h + '_avant']:+.0f} pb)" if h + "_avant" in pr[dev] else ""))
            if KALSHI.get(dev):
                t.append("- Contrôle Kalshi : " + ", ".join(f"{k['reunion']} {k['attendu_pb']:+.0f} pb" for k in KALSHI[dev][:3]))
            t.append("")
        neufs = [c for c in ind_ if dev in INDIC[c]["dev"] and ind_[c].get("neuf")]
        if neufs:
            t += ["## Valeurs nouvelles depuis trois jours\n", *(f"- {INDIC[c]['nom']} ({c}) : {ind_[c]['v']:.{INDIC[c]['dec']}f} {INDIC[c]['u']}, période du {ind_[c]['date']}" for c in neufs), ""]
        t += ["## Indicateurs\n", tete + "\n".join(ligne(c, ind_[c], origine) for c in sorted((c for c in ind_ if dev in INDIC[c]["dev"]), key=cle_tri)), ""]
        with open(chemin("donnees", "fiches", f"{dev}.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(t))
    t = [f"# Comparaison des 8 devises · {AUJ.strftime('%d/%m/%Y')}\n", "Pricing cumulé (pb) : " + " · ".join(
        f"{d} {pr[d].get('3m', 0):+.0f} à 3 mois" + (f", {pr[d]['6m']:+.0f} à 6 mois" if "6m" in pr[d] else "") for d in DEVISES if d in pr and "3m" in pr[d]) + "\n",
        "| famille | " + " | ".join(DEVISES) + " |", "|---" * 9 + "|"]
    for fam in ORDRE_FAM:
        g = {d: ind_.get(f"{'position' if fam == 'positions' else fam}_{d}") for d in DEVISES}
        if sum(v is not None for v in g.values()) >= 5:
            t.append(f"| {fam} | " + " | ".join("" if g[d] is None else f"{g[d]['v']:.2f}".replace(".", ",") + (f" ({g[d]['c']['3m']:+.2f})".replace(".", ",") if "3m" in g[d]["c"] else "") for d in DEVISES) + " |")
    t.append("\nEntre parenthèses : variation sur trois mois.")
    with open(chemin("donnees", "fiches", "MONDE.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(t))


# ================================================================ fils d'actualité

def lire_fil(nom_url):
    nom, url = nom_url
    try:
        racine = ET.fromstring(telecharger(url, delai=30, essais=1))
    except Exception as e:  # noqa: BLE001
        return nom, None, str(e)[:120]
    res = []
    for x in racine.iter():
        if x.tag.split("}")[-1] not in ("item", "entry"):
            continue
        c = {y.tag.split("}")[-1]: y for y in x}
        t = lambda k: html.unescape("".join(c[k].itertext())).strip() if k in c else ""  # noqa: E731
        q = t("pubDate") or t("date") or t("published") or t("updated")
        try:
            d = email.utils.parsedate_to_datetime(q)
        except (TypeError, ValueError):
            try:
                d = dt.datetime.fromisoformat(q.replace("Z", "+00:00"))
            except ValueError:
                continue
        d = d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
        res.append((d, nom, re.sub(r"\s+", " ", t("title")), t("link") or (c["link"].get("href", "") if "link" in c else "")))
    return nom, res, None


def cmd_fil(heures):
    limite = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=heures)
    tout, ko = [], []
    with cf.ThreadPoolExecutor(8) as ex:
        for nom, res, err in ex.map(lire_fil, FILS):
            if res is None:
                ko.append(f"{nom} ({err})")
            else:
                tout += [x for x in res if x[0] >= limite]
    try:
        from zoneinfo import ZoneInfo
        paris = ZoneInfo("Europe/Paris")
    except Exception:  # noqa: BLE001
        paris = dt.timezone(dt.timedelta(hours=1))
    vus = set()
    for d, nom, titre, lien in sorted(tout, reverse=True):
        cle = re.sub(r"\W+", "", titre.lower())[:60]
        if titre and cle not in vus:
            vus.add(cle)
            print(f"{d.astimezone(paris):%d/%m %H:%M} · {nom} · {titre} · {lien}")
    print(f"\n{len(vus)} titres sur {heures} h, {len(FILS) - len(ko)} fils sur {len(FILS)}." + (f" En échec : {', '.join(ko)}" if ko else ""))


if __name__ == "__main__":
    sys.modules.setdefault("sources", sys.modules["__main__"])     # valeur.py réutilise ce module : un seul téléchargement
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "tester":
        cmd_tester(sys.argv[2:])
    elif cmd == "collecter":
        cmd_collecter()
    elif cmd == "fil":
        cmd_fil(int(sys.argv[2]) if len(sys.argv) > 2 else 36)
    else:
        sys.exit("usage : python scripts/sources.py [tester [id…]|collecter|fil [heures]]")
