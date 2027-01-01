"""Du raisonnement de Claude à la page web : contrôle, enregistrement, bilan.

    python scripts/page.py etat       # cases à remplir à ce passage, niveaux en place, réussite mesurée
    python scripts/page.py verifier   # relit sortie/publication.json, affiche les scores obtenus et tout ce qui ne va pas
    python scripts/page.py publier    # recalcule les 56 scores et écrit site/ (les cases refusées gardent leurs anciens faits)
    python scripts/page.py recalculer # la même chose sans nouveaux faits : seules les mesures bougent
    python scripts/page.py bilan      # les biais passés ont-ils eu raison ? (rafraîchit aussi l'onglet Journal)
    python scripts/page.py revue      # périodes closes où le biais s'est trompé et qui attendent une explication
    python scripts/page.py noter      # enregistre les explications de sortie/revue.json
    python scripts/page.py guide      # refait GUIDE.md et dit quelles erreurs répétées attendent une règle
    python scripts/page.py regles     # enregistre les règles de sortie/regles.json

Fichiers à committer après « publier » : site/, GUIDE.md et tous les .csv.
"""
import csv
import datetime as dt
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guide  # noqa: E402
import journal  # noqa: E402
import mesures  # noqa: E402
from commun import DEVISES, SCORE_PAR_NOM, chemin, ecrire_json, lire_json  # noqa: E402

# (id, nom, rythme affiché, âge en jours à partir duquel la case est due, durée en jours, âge maximal d'un fait)
HORIZONS = [("1j", "1 jour", "chaque passage", 1, 1, 3), ("1s", "1 semaine", "chaque passage", 1, 7, 8),
            ("2s", "2 semaines", "chaque passage", 1, 14, 14), ("1m", "1 mois", "le dimanche", 7, 30, 35),
            ("3m", "3 mois", "le dimanche", 7, 91, 60), ("6m", "6 mois", "chaque mois", 31, 182, 100),
            ("1a", "1 an", "chaque mois", 31, 365, 130)]
H = {h[0]: h for h in HORIZONS}
FAITS_MINI = {"1j": 2, "1s": 3, "2s": 3, "1m": 4, "3m": 4, "6m": 4, "1a": 4}      # les séries sont déjà dans les mesures : ces faits-là disent le reste
NOMS = {"USD": "Dollar américain", "EUR": "Euro", "GBP": "Livre sterling", "JPY": "Yen", "CHF": "Franc suisse",
        "CAD": "Dollar canadien", "AUD": "Dollar australien", "NZD": "Dollar néo-zélandais"}
BANQUE_DEVISE = {"fed": "USD", "fomc": "USD", "bce": "EUR", "ecb": "EUR", "boe": "GBP", "boj": "JPY", "bns": "CHF", "snb": "CHF",
                 "boc": "CAD", "rba": "AUD", "rbnz": "NZD"}
POIDS = {"fort": 3, "moyen": 2, "faible": 1, "nul": 0}
PLAFOND_CANAL, COURT_MAX = 3, 180
INTERDITS = re.compile(r"\b(selon|d'après)\b", re.I)
TECHNIQUE = re.compile(r"\b(RSI|MACD|Fibonacci|moyennes? mobiles?|chandeliers?|stochastique|ligne de tendance|surachet\w*|survend\w*)\b", re.I)
PAGES = {"CBOE, VIX": "https://www.cboe.com/tradable_products/vix/vix_historical_data/",      # séries lues mais jamais affichées sur la page
         "FRED SP500": "https://fred.stlouisfed.org/series/SP500", "FRED BAMLH0A0HYM2": "https://fred.stlouisfed.org/series/BAMLH0A0HYM2"}
INTERDITS_REGLE = re.compile(r"\b(toujours|jamais|d'office)\b.{0,40}\b(haussi\w+|baissi\w+)\b|\bverifier\b|sans source|ignorer? (le|les) contrôle", re.I)
PUBLICATION = os.path.join("sortie", "publication.json")
GRILLE = os.path.join("site", "grille.json")


def txt(x):
    return "" if x is None else str(x).strip()


def cle(x):
    return "".join(txt(x).lower().split())


def paris():
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo("Europe/Paris"))
    except Exception:  # noqa: BLE001 : pas de base de fuseaux
        return dt.datetime.now(dt.timezone(dt.timedelta(hours=1)))


MOMENT = paris()
AUJ = MOMENT.date()


def jour(x):
    try:
        return dt.date.fromisoformat(txt(x)[:10])
    except ValueError:
        return None


def age(x):
    d = jour(x)
    return (AUJ - d).days if d else 10 ** 6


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


def dernier_prevu(hid):
    """Dernier jour où l'échéance devait être refaite : dimanche soir, ou premier dimanche du mois pour 6 mois et 1 an."""
    d = AUJ if AUJ.weekday() == 6 and MOMENT.hour >= 14 else AUJ - dt.timedelta(days=(AUJ.weekday() + 1) % 7 or 7)
    while hid in ("6m", "1a") and d.day > 7:
        d -= dt.timedelta(days=7)
    return d


def dues(cases):
    """{échéance: devises à traiter à ce passage}, d'après le calendrier de CONSIGNE.md et non l'âge seul : le soir, les
    échéances courtes sont refaites même si le matin les a déjà traitées. Un passage long manqué est rattrapé dès le suivant."""
    prevu, j, soir = set(), AUJ.weekday(), MOMENT.hour >= 14
    if j < 5 or (j == 6 and soir):
        prevu = {"1j", "1s", "2s"}
    if j == 6 and soir:
        prevu |= {"1m", "3m"} | ({"6m", "1a"} if AUJ.day <= 7 else set())
    res = {}
    for hid, *_ in HORIZONS:
        for d in DEVISES:
            c = (cases.get(d) or {}).get(hid)
            if c and txt(c.get("revu")):          # déjà refaite il y a moins de 4 heures : un second lancement à la main ne recommence pas tout
                fraiche = (MOMENT - dt.datetime.fromisoformat(c["revu"])).total_seconds() < 4 * 3600
            else:
                fraiche = False
            if not c or (hid in prevu and not fraiche) or (j != 5 and hid in ("1m", "3m", "6m", "1a") and (jour(c.get("maj")) or dt.date.min) < dernier_prevu(hid)):
                res.setdefault(hid, []).append(d)
    return res


def niveau(x):
    if isinstance(x, (int, float)) and -3 <= x <= 3:
        return int(x)
    t = txt(x)
    if re.fullmatch(r"[+-]?[0-3]", t):
        return int(t)
    return SCORE_PAR_NOM.get(t.lower())


# ================================================================ barème

def total(faits, hid):
    """Somme des poids, plafonnée à 3 par canal. Un fait tiré d'une donnée déjà mesurée à cette échéance ne compte pas deux fois."""
    par = {}
    for f in faits or []:
        if not mesures.deja_compte(txt(f.get("donnee")), hid):
            k = cle(f.get("canal"))
            par[k] = par.get(k, 0) + POIDS.get(txt(f.get("poids")).lower(), 0)
    return sum(min(PLAFOND_CANAL, v) for v in par.values())


def calculer(case, hid):
    """(poids pour, poids contre) des faits qui comptent."""
    return total(case.get("pour"), hid), total(case.get("contre"), hid)


def noter_tout(neuves, vieilles):
    """Scores des 56 cases : mesures du passage et faits les plus récents. -> {échéance: {devise: {score, mes, fts, detail, niveau, poids}}}"""
    mes, res = mesures.du_passage(), {}
    for hid, *_ in HORIZONS:
        m, pds = mes.get(hid) or {}, {}
        for d in DEVISES:
            c = (neuves.get(d) or {}).get(hid) or (vieilles.get(d) or {}).get(hid) or {}
            pds[d] = calculer(c, hid)
        faits = {d: p - c for d, (p, c) in pds.items()}
        sc = mesures.assembler({d: m[d]["pts"] for d in m}, faits)
        res[hid] = {}
        for d in DEVISES:
            v = (vieilles.get(d) or {}).get(hid) or {}
            res[hid][d] = {"score": sc[d], "mes": round(m[d]["pts"]) if m else 0, "fts": sc[d] - (round(m[d]["pts"]) if m else 0),       # la part des faits, face aux 7 autres elle aussi
                           "niveau": mesures.niveau(sc[d], v.get("niveau") if "score" in v else None), "poids": list(pds[d]),
                           "detail": [[mesures.MESURES[a][0], b, k, j] for a, b, k, j in (m[d]["l"] if m else [])]}
    return res


def raison(v, x):
    """Ce qui a fait bouger un niveau quand le bot n'a pas nommé de fait nouveau : la composante qui a le plus changé."""
    if "score" not in v:
        return "Score recalculé avec les mesures chiffrées."
    av = {a: k for a, _, k, _ in v.get("detail") or []}
    ecarts = [(k - av.get(a, 0), f"{a} : {b}") for a, b, k, _ in x["detail"]] + [(x["fts"] - v.get("fts", 0), "Faits du passage")]
    e, t = max(ecarts, key=lambda y: abs(y[0]))
    return f"{t} ({mesures.fr(e, 0)} points)." if abs(e) >= 1 else "Les autres devises ont bougé."


# ================================================================ données collectées

def donnees():
    """{clé: {valeurs acceptées, date, source, lien, nom}} : ce qu'un fait peut citer par « donnee »."""
    j = lire_json(os.path.join("donnees", "indicateurs.json"), {}) or {}
    pages = {}
    for s in (lire_json(os.path.join("site", "donnees.json"), {}) or {}).get("series", {}).values():
        pages[s["s"]] = s["l"]
    res = {}
    for c, r in (j.get("indicateurs") or {}).items():
        res[c] = {"vals": [r["v"], *[v for v in r["c"].values()], *([r["ecart"]] if "ecart" in r else []), *([r["p"]] if r.get("p") is not None else [])],
                  "date": j.get("le") if r.get("an") else r["date"], "source": r["source"], "lien": pages.get(r["source"], PAGES.get(r["source"], "")), "nom": r["nom"],
                  "h": r["h"], "lente": r["freq"] in ("M", "T", "A") and c != "gdpnow" and not r.get("neuf")}
    for d, x in (j.get("probabilites") or {}).items():
        base = {"mince": x["reunions"][0]["volume"] < 20000, "date": j.get("le"), "source": f"{x['source']}, décisions de la {x['banque']}", "lien": "https://polymarket.com/"}
        res[f"reunions_{d}"] = {**base, "nom": f"Probabilités {x['banque']}", "vals": [v for r in x["reunions"] for v in ([i["p"] for i in r["issues"]] + [r["attendu_pb"]])]}
        for h in ("3m", "6m"):
            p = (j.get("pricing") or {}).get(d, {})
            if h in p:
                res[f"pricing{h}_{d}"] = {**base, "nom": f"Pricing {x['banque']} à {h}", "vals": [p[h], *([p[h + "_avant"], p[h] - p[h + "_avant"]] if h + "_avant" in p else [])]}
    return res


def nombres(t):
    """Nombres d'un texte français : « 1,45 % », « +25 pb », « 1 250 »."""
    res = []
    for m in re.finditer(r"(?<![\w,.])([+\-−]?\d{1,3}(?:[   ]\d{3})+|[+\-−]?\d+)(?:[.,](\d+))?\s*(pb|points? de base)?", t):
        ent = re.sub(r"[   ]", "", m[1]).replace("−", "-")
        v, dec = float(ent + ("." + m[2] if m[2] else "")), len(m[2] or "")
        res.append((v, 10 ** -dec, bool(m[3])))
    return res


def chiffre_exact(texte, d):
    """Au moins un nombre du texte est la valeur collectée (ou une de ses variations), à l'arrondi près."""
    for v, pas, pb in nombres(texte):
        for x in d["vals"]:
            for y in ((x * 100, x) if pb else (x,)):
                if abs(abs(v) - abs(y)) <= pas * .51 + 1e-9:
                    return True
    return False


# ================================================================ contrôles

def verifier_case(dev, hid, c, ancienne, dico):
    """(erreurs bloquantes, avertissements) d'une case. Complète les faits qui citent une donnée collectée."""
    err, avis = [], []
    _, hnom, _, _, _, fait_max = H[hid]
    if not txt(c.get("court")) or len(txt(c["court"])) > COURT_MAX:
        err.append(f"« court » vide ou de plus de {COURT_MAX} caractères")
    if not txt(c.get("resume")):
        err.append("« resume » vide")
    if not [m for m in c.get("moteurs") or [] if txt(m.get("nom")) and txt(m.get("preuve"))]:
        err.append("au moins un moteur avec « nom » et « preuve »")
    for k in ("pas_plus_haut", "pas_plus_bas"):
        if not txt(c.get(k)):
            err.append(f"« {k} » vide")
    if hid != "1j" and not txt(c.get("bascule")):
        err.append("« bascule » vide : quel fait daté ou quel chiffre ferait changer ce biais ?")
    for sens in ("pour", "contre"):
        faits = c.get(sens) or []
        if not faits:
            err.append(f"« {sens} » vide : il y a toujours au moins un fait de chaque côté")
        for i, f in enumerate(faits, 1):
            ou = f"{sens} {i}"
            if not txt(f.get("fait")) or not txt(f.get("canal")):
                err.append(f"{ou} : « fait » et « canal » obligatoires")
            if txt(f.get("poids")).lower() not in POIDS:
                err.append(f"{ou} : « poids » doit être fort, moyen, faible ou nul")
            k = txt(f.get("donnee"))
            if k:
                d = dico.get(k)
                if not d:
                    err.append(f"{ou} : donnée « {k} » absente de la collecte du jour. Retire le fait ou donne une source et une date")
                elif d.get("lente") and hid in ("1j", "1s", "2s"):
                    err.append(f"{ou} : « {k} » est une statistique déjà connue du marché : elle ne porte pas un biais à {hnom} (échéances : {', '.join(d['h'])})")
                elif not chiffre_exact(txt(f.get("fait")), d):
                    err.append(f"{ou} : aucun chiffre du texte ne correspond à la donnée « {k} » (valeurs collectées : "
                               + ", ".join(f"{x:g}" for x in d["vals"][:6]) + ")")
                elif (k.startswith(("reer_", "ppa_")) and txt(f.get("poids")).lower() == "fort") or (k.startswith("courant_") and txt(f.get("poids")).lower() != "faible"):
                    err.append(f"{ou} : la valorisation est moyenne au plus, le solde courant toujours faible (METHODE, section 4 bis)")
                else:
                    f.setdefault("source", d["source"])
                    f.setdefault("lien", d["lien"])
                    f["date"] = d["date"]
                    if hid not in d.get("h", H) and hid in ("6m", "1a"):
                        avis.append(f"{ou} : « {k} » est une donnée de court terme, son poids à {hnom} se discute")
                    if d.get("mince") and txt(f.get("poids")).lower() == "fort":
                        avis.append(f"{ou} : marché de prédiction peu liquide, il ne porte pas un fait fort. Cherche une cotation à terme ou baisse le poids")
            else:
                manque = [x for x in ("source", "lien", "date") if not txt(f.get(x))]
                if manque:
                    err.append(f"{ou} : il manque {', '.join(manque)} (ou une clé « donnee »)")
                elif jour(f["date"]) is None or age(f["date"]) < -1:
                    err.append(f"{ou} : date « {f['date']} » illisible ou future")
                elif age(f["date"]) > fait_max:
                    err.append(f"{ou} : fait de {age(f['date'])} jours, trop ancien pour l'échéance {hnom} ({fait_max} jours au plus)")
                elif txt(f.get("lien")) and not txt(f["lien"]).startswith("https://"):
                    err.append(f"{ou} : « lien » doit être une adresse https complète")
            if INTERDITS.search(txt(f.get("fait"))):
                err.append(f"{ou} : écris le fait, pas l'avis de quelqu'un (« selon », « d'après »)")
    tout = " ".join([txt(c.get(k)) for k in ("court", "resume", "pas_plus_haut", "pas_plus_bas", "bascule")]
                    + [txt(f.get("fait")) for s in ("pour", "contre") for f in c.get(s) or []])
    if TECHNIQUE.search(tout):
        err.append(f"analyse technique interdite (« {TECHNIQUE.search(tout)[0]} »)")
    if ancienne and hid != "1j" and not err and not txt(c.get("changement")):
        x, y = (lambda z: z[0] - z[1])(calculer(c, hid)), (lambda z: z[0] - z[1])(calculer(ancienne, hid))
        if abs(x - y) >= 3 or x * y < 0:
            err.append(f"le solde des faits passe de {y:+d} à {x:+d} : nomme le fait nouveau dans « changement »")
    nb = len(c.get("pour") or []) + len(c.get("contre") or [])
    if nb < FAITS_MINI[hid]:
        avis.append(f"{nb} fait(s) seulement, {FAITS_MINI[hid]} attendus à cette échéance")
    if hid in ("1m", "3m", "6m", "1a") and len({cle(f.get("canal")) for s in ("pour", "contre") for f in c.get(s) or []}) < 3:
        avis.append("moins de 3 canaux différents : le raisonnement repose sur une seule idée")
    if ancienne and txt(ancienne.get("resume")) == txt(c.get("resume")) and hid != "1j":
        avis.append("« resume » identique à la version précédente")
    # Sens de la position des fonds : le signe d'abord, le centile ensuite
    pos = dico.get(f"position_{dev}")
    if pos:
        for ph in re.split(r"[.;]\s", tout.lower()):
            if "fonds" in ph and ((pos["vals"][0] > 0 and re.search(r"\bvendeu", ph)) or (pos["vals"][0] < 0 and re.search(r"\bacheteu", ph))):
                avis.append(f"sens de la position des fonds à revoir : position nette {pos['vals'][0]:+.1f} % de l'intérêt ouvert")
                break
    return err, avis


def controler(pub, vieille):
    """Contrôle toute la publication. Renvoie (cases valides, erreurs par case, avertissements)."""
    dico = donnees()
    bonnes, erreurs, avis = {}, [], []
    cases, vc = pub.get("cases") or {}, vieille.get("cases") or {}
    for dev, x in cases.items():
        if dev not in DEVISES:
            erreurs.append(f"devise inconnue : {dev}")
            continue
        for hid, c in (x or {}).items():
            if hid not in H or not isinstance(c, dict):
                erreurs.append(f"{dev} : échéance inconnue « {hid} »")
                continue
            e, a = verifier_case(dev, hid, c, (vc.get(dev) or {}).get(hid), dico)
            erreurs += [f"{dev} {H[hid][1]} : {m}" for m in e]
            avis += [f"{dev} {H[hid][1]} : {m}" for m in a]
            if not e:
                bonnes.setdefault(dev, {})[hid] = c
    # Cases dues mais absentes
    for hid, l in dues(vc).items():
        abs_ = [d for d in l if hid not in (cases.get(d) or {})]
        if abs_:
            avis.append(f"{H[hid][1]} : case(s) due(s) et absente(s) : {', '.join(abs_)}")
    f_ = [f for x in bonnes.values() for c in x.values() for s in ("pour", "contre") for f in c[s]]
    if len(f_) >= 60 and not any(txt(f["poids"]).lower() == "fort" for f in f_):
        avis.append(f"aucun fait fort sur {len(f_)} : relis la définition (METHODE, section 4 bis), puis confirme ou corrige")
    tromp = {c["c"] for c in (lire_json(os.path.join("site", "guide.json"), {}) or {}).get("canaux", []) if c["etat"] == "trompeur"}
    for f in f_:
        if txt(f["poids"]).lower() == "fort" and txt(f["canal"]).lower() in tromp:
            avis.append(f"canal « {txt(f['canal'])} » trompeur d'après le guide : pas de fait fort (« {txt(f['fait'])[:60]} »)")
    # Faits qui répètent une mesure : montrés, mais sans effet sur le score
    for hid, hnom, *_ in HORIZONS:
        seules = [d for d in DEVISES if (c := (bonnes.get(d) or {}).get(hid)) and not any(calculer(c, hid))]
        if len(seules) >= 5:
            avis.append(f"{hnom} : aucun fait propre pour {', '.join(seules)}. Les mesures décident seules : cherche une décision, une surprise, un discours ou un rendez-vous que les séries ne voient pas")
    # Rendez-vous importants oubliés dans l'agenda
    vus = {(quand_iso(e.get("quand"))[:10], txt(e.get("devise"))) for e in pub.get("agenda") or []}
    cal = lire_json(os.path.join("donnees", "calendrier.json"), []) or []
    for e in cal:
        d = txt(e.get("quand"))[:10]
        if txt(e.get("importance")) == "forte" and jour(d) and 0 <= -age(d) <= 7 and (d, txt(e.get("devise"))) not in vus:
            avis.append(f"agenda : {e.get('devise')} {d} « {txt(e.get('titre'))} » (importance forte) absent")
    return bonnes, erreurs, avis


# ================================================================ écriture

def quand_iso(q):
    """« 2027-01-15T14:30 » ou « jeu. 15/01 14:30 » -> ISO, heure de Paris."""
    q = txt(q)
    m = re.match(r"(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}:\d{2}))?", q)
    if m:
        return m[1] + (f"T{m[2]}" if m[2] else "")
    m = re.search(r"(\d{1,2})/(\d{1,2})(?:/(\d{4}))?(?:\D{1,4}(\d{1,2})[:h](\d{2}))?", q)
    if not m:
        return ""
    try:
        d = dt.date(int(m[3] or AUJ.year), int(m[2]), int(m[1]))
        if not m[3] and (AUJ - d).days > 60:
            d = d.replace(year=d.year + 1)
    except ValueError:
        return ""
    return d.isoformat() + (f"T{int(m[4]):02d}:{m[5]}" if m[4] else "")


def agenda(pub, ancien):
    vus = {}
    for e in pub.get("agenda") or ancien or []:
        iso, nom = quand_iso(e.get("quand")), txt(e.get("evenement"))
        if not iso or not nom or iso[:10] < AUJ.isoformat():
            continue
        b = next((x for x in BANQUE_DEVISE if re.search(rf"\b{x}\b", nom, re.I)), None)
        dev = BANQUE_DEVISE[b] if b and "cision" in nom else txt(e.get("devise"))
        vus.setdefault((iso[:10], dev, b if b and "cision" in nom else cle(nom)[:24]),
                       {"quand": iso, "devise": dev, "evenement": nom, "attendu": txt(e.get("attendu")), "enjeu": txt(e.get("enjeu"))})
    return sorted(vus.values(), key=lambda e: e["quand"])


def taux(pub, ancien):
    """Prochaine réunion de chaque banque : cotation citée par Claude, sinon marché de prédiction, sinon l'ancienne si elle court encore."""
    res = {d: t for d, t in (ancien or {}).items() if txt(t.get("reunion_iso")) >= AUJ.isoformat() and age(t.get("cote_le")) <= 5}
    for d, x in ((lire_json(os.path.join("site", "donnees.json"), {}) or {}).get("probas") or {}).items():
        if x.get("reunions"):
            r = x["reunions"][0]
            av = (x.get("avant") or {}).get(r["reunion"], {})
            res[d] = {"banque": x["banque"], "reunion": f"{r['reunion'][8:10]}/{r['reunion'][5:7]}", "reunion_iso": r["reunion"], "cote_le": AUJ.isoformat(),
                      "source": x["source"] + (", marché peu liquide" if r["volume"] < 20000 else ""),
                      "issues": [{"issue": i["issue"], "actuel": i["p"], "semaine": av.get(i["issue"])} for i in r["issues"] if i["p"] >= 1 or i["pb"] == 0]}
    refus = []
    for d, t in (pub.get("taux") or {}).items():
        iss = [i for i in t.get("issues") or [] if txt(i.get("issue")) and isinstance(i.get("actuel"), (int, float))]
        if d not in DEVISES or not all(txt(t.get(k)) for k in ("banque", "reunion_iso", "source", "cote_le")) or not iss \
                or not 95 <= sum(i["actuel"] for i in iss) <= 105 or age(t["cote_le"]) > 5:
            refus.append(f"taux {d} : il faut banque, reunion_iso, source, cote_le (5 jours au plus) et des issues dont la somme fait 100 %")
            continue
        res[d] = {"banque": txt(t["banque"]), "reunion": f"{txt(t['reunion_iso'])[8:10]}/{txt(t['reunion_iso'])[5:7]}", "reunion_iso": txt(t["reunion_iso"])[:10],
                  "source": txt(t["source"]), "cote_le": txt(t["cote_le"])[:10], "issues": [{"issue": txt(i["issue"]), "actuel": i["actuel"], "semaine": i.get("semaine")} for i in iss]}
    return res, refus


def points(hist):
    """Ne garde que les changements de niveau. « effet » : premier jour dont le fixing suit la décision, noté
    seulement s'il diffère de la date. Deux revues pour le même fixing : la dernière l'emporte."""
    par = {}
    for h in hist:
        if txt(h.get("date")) and h.get("niveau") is not None:
            par[txt(h.get("effet"))[:10] or txt(h["date"])[:10]] = (txt(h["date"])[:10], int(h["niveau"]))
    res = []
    for e in sorted(par):
        d, n = par[e]
        if not res or res[-1]["niveau"] != n:
            res.append({"date": d, "niveau": n, **({"effet": e} if e != d else {})})
    return res


def amorce_2s(dev):
    """Départ de l'historique « 2 semaines » : les biais publiés par la version Discord du bot (historique.csv)."""
    pts = []
    for l in lire_csv("historique.csv"):
        d, n, avant = jour(l.get("date")), niveau(l.get("nouveau")), niveau(l.get("ancien"))
        if txt(l.get("devise")) == dev and d and n is not None:
            if not pts and avant is not None and d.isoformat() > "2026-12-05":
                pts.append({"date": "2026-12-05", "niveau": avant, "effet": "2026-12-06"})
            pts.append({"date": d.isoformat(), "niveau": n, "effet": (d + dt.timedelta(days=1)).isoformat()})     # heure inconnue : le jour d'après
    return pts


def ecrire_scores(sc, eff):
    """site/scores.json : les 56 scores de chaque passage, au premier jour dont le fixing suit la décision.
    s : le score ; m : la part des mesures ; f : la part des faits. Les trois sont jugées séparément."""
    j = lire_json(os.path.join("site", "scores.json"), None) or {"devises": DEVISES, "dates": []}
    if j["dates"] and j["dates"][-1] == eff:
        j["dates"].pop()
    k = len(j["dates"])
    j["dates"] = (j["dates"] + [eff])[-800:]
    for part, champ in (("s", "score"), ("m", "mes"), ("f", "fts")):
        for hid, *_ in HORIZONS:
            l = (j.setdefault(part, {}).get(hid) or [])[:k]
            j[part][hid] = ([None] * (k - len(l)) + l + [[sc[hid][d][champ] for d in DEVISES]])[-800:]
    with open(chemin("site", "scores.json.tmp"), "w", encoding="utf-8") as f:
        json.dump(j, f, separators=(",", ":"))
    os.replace(chemin("site", "scores.json.tmp"), chemin("site", "scores.json"))


def ecrire_cours():
    """site/cours.json : fixings BCE depuis novembre 2025, en dollars par unité (le journal a besoin de toute l'histoire
    des biais). En cas de panne, l'ancien fichier reste."""
    import valeur
    jours = valeur.bce_historique(dt.date(2025, 11, 1))
    autres = [d for d in DEVISES if d != "USD"]
    dates = [d for d in sorted(jours) if all(jours[d].get(x) for x in autres)]
    if not dates:
        raise RuntimeError("aucun fixing complet")
    with open(chemin("site", "cours.json.tmp"), "w", encoding="utf-8") as f:
        json.dump({"source": "BCE, taux de référence", "dates": [d.isoformat() for d in dates],
                   "usd": {x: [float(f"{jours[d][x]:.6g}") for d in dates] for x in autres}}, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(chemin("site", "cours.json.tmp"), chemin("site", "cours.json"))


def charger():
    if not os.path.exists(chemin(PUBLICATION)):
        sys.exit(f"ERREUR : {PUBLICATION} n'existe pas")
    return lire_json(PUBLICATION, {}) or {}, lire_json(GRILLE, {}) or {}


def montrer(sc, quels=None):
    """Classement par échéance : score (mesures, faits)."""
    print("\n| échéance | de la plus forte à la plus faible : score (mesures ; faits) |\n|---|---|")
    for hid, hnom, *_ in HORIZONS:
        if not quels or hid in quels:
            print(f"| {hnom} | " + " · ".join(f"{d} {x['score']:+d} ({x['mes']:+d} ; {x['fts']:+d})" for d, x in sorted(sc[hid].items(), key=lambda y: -y[1]["score"])) + " |")


def cmd_verifier():
    pub, vieille = charger()
    bonnes, err, avis = controler(pub, vieille)
    print(f"{sum(len(x) for x in bonnes.values())} case(s) valides.")
    montrer(noter_tout(bonnes, vieille.get("cases") or {}), {h for x in (pub.get("cases") or {}).values() for h in x})
    for titre, l in (("À CORRIGER (la case ne sera pas publiée)", err), ("À REVOIR", avis)):
        if l:
            print(f"\n{titre} : {len(l)}\n" + "\n".join(f"- {x}" for x in l))
    n = {}
    for m in err + avis:
        n[guide.categorie(m)] = n.get(guide.categorie(m), 0) + 1
    ecrire_csv("controles.csv", guide.COLS_CONTROLES, (lire_csv("controles.csv") + [{"date": AUJ.isoformat(), "categorie": c, "n": k} for c, k in n.items()])[-3000:])
    sys.exit(3 if err else 0)


def cmd_releve():
    """page.py releve <vix|wti> <valeur> [AAAA-MM-JJ] <source> : dernier cours lu dans le fil, pour que les mesures courtes ne datent pas de plusieurs jours."""
    if len(sys.argv) < 5 or sys.argv[2] not in ("vix", "wti"):
        sys.exit("usage : python scripts/page.py releve <vix|wti> <valeur> [AAAA-MM-JJ, jour de la cotation] <source>")
    cle, v = sys.argv[2], float(sys.argv[3].replace(",", "."))
    le = jour(sys.argv[4]) if re.fullmatch(r"\d{4}-\d\d-\d\d", sys.argv[4]) else None
    source, le = " ".join(sys.argv[5 if le else 4:]), le or AUJ
    if le > AUJ or not source:
        sys.exit("refusé : date dans le futur, ou source absente")
    s = ((lire_json(os.path.join("donnees", "series.json"), {}) or {}).get("series") or {}).get(cle)
    if not s:
        sys.exit(f"{cle} : aucune série officielle à prolonger. Lance d'abord la collecte.")
    (j, avant), borne = s[-1], {"vix": .7, "wti": .3}[cle]
    if le.toordinal() <= j:
        sys.exit(f"inutile : la série officielle va déjà jusqu'au {dt.date.fromordinal(j).isoformat()}")
    if v <= 0 or abs(math.log(v / avant)) > borne:
        sys.exit(f"refusé : {v} contre {avant} le {dt.date.fromordinal(j).isoformat()}, écart invraisemblable. Vérifie l'unité et la source.")
    r = lire_json(os.path.join("donnees", "releves.json"), {}) or {}
    r[cle] = {"v": v, "date": le.isoformat(), "source": source}
    ecrire_json(os.path.join("donnees", "releves.json"), r)
    print(f"{cle} : {v} le {le.isoformat()} ({r[cle]['source']}), après {avant} le {dt.date.fromordinal(j).isoformat()}, soit {100 * (v / avant - 1):+.1f} %")


def cmd_recalculer():
    cmd_publier({})


def cmd_publier(pub=None):
    if pub is None:
        pub, vieille = charger()
        bonnes, err, avis = controler(pub, vieille)
    else:
        vieille, bonnes, err, avis = lire_json(GRILLE, {}) or {}, {}, [], []
    vc, auj, cases, histo, preuves = vieille.get("cases") or {}, AUJ.isoformat(), {}, [], []
    eff = journal.effet(MOMENT).isoformat()
    sc = noter_tout(bonnes, vc)
    for dev in DEVISES:
        cases[dev] = {}
        for hid, _, _, du, _, _ in HORIZONS:
            neuve, v, x = (bonnes.get(dev) or {}).get(hid), (vc.get(dev) or {}).get(hid), sc[hid][dev]
            if neuve is None and not v:
                continue
            c, n = neuve or v, x["niveau"]
            hist = points(((v or {}).get("historique") or (amorce_2s(dev) if hid == "2s" else [])) + [{"date": auj, "niveau": n, "effet": eff}])
            chg = txt(neuve.get("changement")) if neuve else ""
            if v and int(v["niveau"]) != n and not chg:
                chg = raison(v, x)
            faits = lambda s: [{**{k: f[k] for k in ("fait", "mecanisme", "poids", "canal", "source", "lien", "date", "donnee") if txt(f.get(k))},  # noqa: E731
                                **({"mesure": 1} if mesures.deja_compte(txt(f.get("donnee")), hid) else {})} for f in c.get(s) or []]             # noqa: B023
            cases[dev][hid] = {**{k: txt(c.get(k)) for k in ("court", "resume", "pas_plus_haut", "pas_plus_bas", "bascule") if txt(c.get(k))},
                               **({"changement": chg or txt(c.get("changement"))} if chg or txt(c.get("changement")) else {}),
                               "moteurs": [{"nom": txt(m["nom"]), "preuve": txt(m["preuve"])} for m in c.get("moteurs") or [] if txt(m.get("nom"))],
                               "pour": faits("pour"), "contre": faits("contre"), **x, "maj": auj if neuve else v["maj"],
                               **({"revu": MOMENT.isoformat(timespec="minutes")} if neuve else {"revu": v["revu"]} if v.get("revu") else {}),
                               "depuis": hist[-1]["date"], "historique": hist, "perime": not neuve and age(v.get("maj")) >= du}
            if neuve or "score" not in v or int(v["niveau"]) != n:
                histo.append({"date": auj, "effet": eff, "changement": chg, "devise": dev, "horizon": hid, "niveau": n, "score": x["score"], "mesures": x["mes"],
                              "pour": x["poids"][0], "contre": x["poids"][1], "court": txt(c.get("court"))})
            if neuve:
                preuves += [{"date": auj, "effet": eff, "devise": dev, "horizon": hid, "sens": 1 if s == "pour" else -1, "poids": f["poids"], "canal": f["canal"], "fait": f["fait"],
                             "date_fait": f["date"], "source": f["source"], "lien": f.get("lien"), "donnee": f.get("donnee")} for s in ("pour", "contre") for f in neuve[s]]
    ecrire_scores(sc, eff)
    tx, refus = taux(pub, vieille.get("taux"))
    ecrire_json(GRILLE, {"maj": paris().isoformat(timespec="minutes"), "horizons": [{"id": h[0], "nom": h[1], "cadence": h[2]} for h in HORIZONS],
                         "devises": [{"code": d, "nom": NOMS[d]} for d in DEVISES], "cases": cases, "seuils": list(mesures.SEUILS), "taux": tx, "agenda": agenda(pub, vieille.get("agenda"))})
    if histo:
        faites = {(l["devise"], l["horizon"]) for l in histo}
        garde = lambda nom, f: [l for l in lire_csv(nom) if (l.get("effet") or l["date"]) != eff or (l["devise"], l["horizon"]) not in f]  # noqa: E731
        ecrire_csv("grille_historique.csv", ["date", "effet", "devise", "horizon", "niveau", "score", "mesures", "pour", "contre", "court", "changement"], garde("grille_historique.csv", faites) + histo)
        ecrire_csv("preuves.csv", ["date", "effet", "devise", "horizon", "sens", "poids", "canal", "fait", "date_fait", "source", "lien", "donnee"], garde("preuves.csv", {(l["devise"], l["horizon"]) for l in preuves}) + preuves)
    try:
        ecrire_cours()
        cours = "à jour"
    except Exception as e:  # noqa: BLE001 : la page garde ses anciens cours
        cours = f"ÉCHEC ({e}), anciens cours gardés"
    ecrire_journal()
    vides = [f"{d} {h[1]}" for d in DEVISES for h in HORIZONS if h[0] not in cases[d]]
    print(f"{sum(len(x) for x in bonnes.values())} case(s) publiées, 56 scores recalculés, {len(vides)} vide(s){' : ' + ', '.join(vides) if vides else ''}. Cours : {cours}. Réunions : {', '.join(sorted(tx)) or 'aucune'}.")
    if err or refus:
        print(f"\nREFUSÉ : {len(err + refus)}\n" + "\n".join(f"- {x}" for x in err + refus))
    if avis:
        print(f"\n{len(avis)} point(s) à revoir, listés par « verifier ».")
    sys.exit(3 if err or refus else 0)


# ================================================================ état et bilan

COLS_REVUE = ["date", "horizon", "periode", "devise", "type", "cause"]
CAUSES = ("fait faux", "mécanisme faux", "déjà pricé", "autre moteur", "choc imprévu")


def notes():
    return journal.tout(lire_json(GRILLE, {}), lire_json(os.path.join("site", "cours.json")))


def ecrire_journal():
    """site/journal.json : ce que la page ne peut pas calculer seule (raisons des changements, réussite des canaux,
    explications des erreurs). Le reste, elle le calcule à partir de grille.json et cours.json."""
    histo, chg = {}, []
    for l in sorted(lire_csv("grille_historique.csv"), key=lambda l: l.get("effet") or l["date"]):
        c = (l["devise"], l["horizon"])
        if c in histo and histo[c] != l["niveau"]:
            chg.append({"le": l["date"], "e": l.get("effet") or l["date"], "d": c[0], "h": c[1], "de": int(histo[c]), "a": int(l["niveau"]),
                        "r": txt(l.get("changement")) or txt(l.get("court"))})
        histo[c] = l["niveau"]
    j = {"maj": MOMENT.isoformat(timespec="minutes"), "changements": chg[::-1][:3000], "canaux": journal.canaux(notes(), lire_csv("preuves.csv")),
         "revues": [{"h": l["horizon"], "p": l["periode"], "d": l["devise"], "t": l["type"], "c": l["cause"]} for l in lire_csv("revues.csv")]}
    with open(chemin("site", "journal.json.tmp"), "w", encoding="utf-8") as f:
        json.dump(j, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(chemin("site", "journal.json.tmp"), chemin("site", "journal.json"))
    ecrire_guide()
    return j


def ecrire_guide():
    """GUIDE.md et site/guide.json, refaits à chaque publication, revue ou bilan."""
    g, regles = guide.construire(notes(), lire_csv("preuves.csv"), lire_csv("revues.csv"), lire_csv("controles.csv"), lire_csv("regles.csv"),
                                 lire_json("sources_etat.json", {}) or {}, MOMENT)
    ecrire_csv("regles.csv", guide.COLS_REGLES, regles)
    with open(chemin("GUIDE.md"), "w", encoding="utf-8") as f:
        f.write(guide.en_texte(g, lire_json(os.path.join("site", "test.json"), {}), parts_jugees()))
    ecrire_json(os.path.join("site", "guide.json"), g)
    return g


def parts_jugees():
    """{"score"|"mesures"|"faits": {échéance: bilan}} : chaque part du score jugée seule, sur les passages en direct."""
    j, c = lire_json(os.path.join("site", "scores.json"), {}) or {}, lire_json(os.path.join("site", "cours.json"), {}) or {}
    if not j.get("dates") or not c.get("dates"):
        return {}
    jours = [dt.date.fromisoformat(d) for d in c["dates"]]
    pan, res = journal.paniers(c["usd"], len(jours)), {}
    for part, nom in (("s", "score"), ("m", "mesures"), ("f", "faits")):
        for hid, *_ in HORIZONS:
            l = (j.get(part) or {}).get(hid) or []
            histos = {d: [{"date": e, "niveau": mesures.niveau(x[i])} for e, x in zip(j["dates"], l) if x] for i, d in enumerate(j["devises"])}
            res.setdefault(nom, {})[hid] = journal.bilan(journal.noter(hid, histos, jours, pan))
    return res


def cmd_guide():
    g = ecrire_guide()
    print(guide.en_texte(g, lire_json(os.path.join("site", "test.json"), {})))
    att = [m for m in g["motifs"] if m["attente"]]
    if att:
        print(f"{len(att)} erreur(s) répétée(s) sans règle : écris sortie/regles.json (FORMATS.md), puis « regles ».")


def cmd_regles():
    """Une règle ne naît que d'un motif répété, repéré par le script. Douze règles vivantes au plus."""
    props = lire_json(os.path.join("sortie", "regles.json"), None)
    if not isinstance(props, list):
        sys.exit("ERREUR : sortie/regles.json absent, ou ce n'est pas une liste")
    g, regles, refus, n = ecrire_guide(), lire_csv("regles.csv"), [], 0
    att = {m["id"] for m in g["motifs"] if m["attente"]}
    for p in props:
        m, dev, can = txt(p.get("motif")), [d for d in p.get("devises") or []], txt(p.get("canal")).lower()
        vives = sum(r["statut"] != "retirée" for r in regles)
        if m not in att:
            refus.append(f"« {m} » n'est pas une erreur répétée en attente : une erreur isolée ne fait pas une règle")
        elif not 30 <= len(txt(p.get("regle"))) <= 240 or any(d not in DEVISES for d in dev):
            refus.append(f"« {m} » : règle de 30 à 240 caractères, devises parmi les 8")
        elif INTERDITS_REGLE.search(txt(p.get("regle"))):
            refus.append(f"« {m} » : une règle ne fixe pas un niveau d'avance et ne touche ni aux contrôles ni aux sources exigées")
        elif vives >= guide.MAX_REGLES:
            refus.append(f"« {m} » : déjà {guide.MAX_REGLES} règles vivantes, attends qu'une soit retirée")
        else:
            num = max([int(r["id"][1:]) for r in regles] or [0]) + 1
            regles.append({"id": f"R{num}", "ne_le": AUJ.isoformat(), "motif": m, "devises": " ".join(dev), "canal": can, "regle": txt(p["regle"]), "statut": "à l'essai", "juge_le": ""})
            att.discard(m)
            n += 1
    ecrire_csv("regles.csv", guide.COLS_REGLES, regles)
    ecrire_guide()
    print(f"{n} règle(s) à l'essai." + ("\nREFUSÉ :\n" + "\n".join(f"- {x}" for x in refus) if refus else ""))
    sys.exit(3 if refus else 0)


def cmd_bilan():
    try:
        ecrire_cours()
    except Exception as e:  # noqa: BLE001
        print(f"Cours non rafraîchis ({e}) : calcul sur les derniers connus.\n")
    j, nt, vide = ecrire_journal(), notes(), True
    f = lambda x, s="", d=0: "" if x is None else f"{x:{s}.{d}f}".replace(".", ",")  # noqa: E731
    print("| échéance | périodes closes | dans le sens | intervalle à 95 % | mouvement moyen dans le sens | référence naïve | corrélation de rang |\n" + "|---" * 7 + "|")
    for hid, hnom, *_ in HORIZONS:
        b = journal.bilan(nt[hid])
        if b["n"]:
            vide = False
            iv = f"{f(b['bas'])} à {f(b['haut'])} %" if "bas" in b else "trop tôt"
            print(f"| {hnom} | {b['periodes']} | {b['ok']}/{b['n']} ({f(b['pct'])} %) | {iv} | {f(b['gain'], '+', 2)} % | {f(b['naif_pct'])} % | {f(b['ic'], '+', 2)} |")
    if vide:
        print("| aucune période close | | | | | | |")
    for hid in ("1s", "2s", "1m"):
        b = journal.bilan(nt[hid])
        if b["n"] >= 8:
            print(f"\n{H[hid][1]} · par devise : " + ", ".join(f"{d} {v[0]}/{v[1]}" for d, v in b["devise"].items())
                  + " · par force : " + ", ".join(f"±{k} {v[0]}/{v[1]} ({f(v[2], '+', 2)} %)" for k, v in b["force"].items()))
    if j["canaux"]:
        print("\nCanaux : " + ", ".join(f"{c['nom']} {c['ok']}/{c['n']}" for c in j["canaux"] if c["n"] >= 5))
    if j["revues"]:
        print("Causes d'erreur : " + ", ".join(f"{t} {sum(r['t'] == t for r in j['revues'])}" for t in CAUSES))
    print("\nUn intervalle qui contient 50 % ne se distingue pas du hasard. Une référence naïve aussi bonne que le biais veut dire qu'il n'apporte rien.")


def a_revoir():
    """Erreurs nettes des deux dernières périodes closes de chaque échéance (sauf 1 jour), sans explication enregistrée."""
    faites = {(l["horizon"], l["periode"], l["devise"]) for l in lire_csv("revues.csv")}
    res = []
    for hid, per in notes().items():
        if hid != "1j":
            for p in [x for x in per if x["fini"]][-2:]:
                res += [(hid, p, x) for x in p["l"] if (x["v"] == "manque" or (x["v"] == "non" and abs(x["z"]) >= .5)) and (hid, p["id"], x["d"]) not in faites]
    return res


def cmd_revue():
    l = a_revoir()
    if not l:
        print("Rien à expliquer.")
        return
    pr = {}
    for x in lire_csv("preuves.csv"):
        pr.setdefault((x["devise"], x["horizon"]), {}).setdefault(x.get("effet") or x["date"], []).append(x)
    print(f"{len(l)} erreur(s) à expliquer. Écris sortie/revue.json : [{{\"horizon\", \"periode\", \"devise\", \"type\", \"cause\"}}], puis « noter ».\nTypes : {', '.join(CAUSES)}\n")
    for hid, p, x in l:
        g = pr.get((x["d"], hid), {})
        e = max((k for k in g if k <= p["jour0"]), default=None)
        print(f"- horizon {hid}, periode {p['id']}, {x['d']} : biais {x['n']:+d}, réel {x['mvt']:+.2f} % du {p['jour0']} au {p['jour1']} ({abs(x['z']):.1f} fois un mouvement normal)")
        for q in g.get(e, []):
            print(f"    {'pour' if q['sens'] == '1' else 'contre'} · {q['poids']} · {q['canal']} · {q['fait']}")


def cmd_noter():
    lignes = lire_json(os.path.join("sortie", "revue.json"), None)
    if not isinstance(lignes, list):
        sys.exit("ERREUR : sortie/revue.json absent, ou ce n'est pas une liste")
    attendues, bonnes, refus = {(h, p["id"], x["d"]) for h, p, x in a_revoir()}, [], []
    for l in lignes:
        c = (txt(l.get("horizon")), txt(l.get("periode")), txt(l.get("devise")))
        if c not in attendues:
            refus.append(f"{c} : pas dans la liste de « revue »")
        elif txt(l.get("type")) not in CAUSES or not 20 <= len(txt(l.get("cause"))) <= 240:
            refus.append(f"{c} : type parmi {', '.join(CAUSES)}, et cause de 20 à 240 caractères")
        else:
            bonnes.append({"date": AUJ.isoformat(), "horizon": c[0], "periode": c[1], "devise": c[2], "type": txt(l["type"]), "cause": txt(l["cause"])})
    ecrire_csv("revues.csv", COLS_REVUE, lire_csv("revues.csv") + bonnes)
    ecrire_journal()
    print(f"{len(bonnes)} explication(s) enregistrée(s)." + ("\nREFUSÉ :\n" + "\n".join(f"- {x}" for x in refus) if refus else ""))
    sys.exit(3 if refus else 0)


def cmd_etat():
    g = lire_json(GRILLE, {}) or {}
    vc = g.get("cases") or {}
    a_faire = dues(vc)
    print(f"{AUJ:%d/%m/%Y}, dernière publication : {txt(g.get('maj'))[:16] or 'jamais'}\n")
    print("| devise | " + " | ".join(h[1] for h in HORIZONS) + " |\n" + "|---" * 8 + "|")
    for d in DEVISES:
        l = []
        for hid, *_ in HORIZONS:
            v = (vc.get(d) or {}).get(hid)
            l.append("vide" if not v else f"{v.get('score', v['niveau']):+d} depuis {v['depuis'][8:10]}/{v['depuis'][5:7]}, revu il y a {age(v['maj'])} j")
        print(f"| {d} | " + " | ".join(l) + " |")
    print("\nCases dues : " + (" · ".join(f"{h[1]} ({'les 8' if len(a_faire[h[0]]) == 8 else ', '.join(a_faire[h[0]])})" for h in HORIZONS if h[0] in a_faire) or "aucune"))
    bl = {h: journal.bilan(x) for h, x in notes().items()}
    if any(b["n"] for b in bl.values()):
        print("Réussite mesurée : " + " · ".join(f"{h} {b['ok']}/{b['n']}" for h, b in bl.items() if b["n"]))
    if n := len(a_revoir()):
        print(f"{n} erreur(s) d'une période close à expliquer : « python scripts/page.py revue »")


if __name__ == "__main__":
    cmds = {"etat": cmd_etat, "verifier": cmd_verifier, "publier": cmd_publier, "recalculer": cmd_recalculer, "bilan": cmd_bilan, "revue": cmd_revue, "noter": cmd_noter, "guide": cmd_guide, "regles": cmd_regles, "releve": cmd_releve}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds or (len(sys.argv) != 2 and sys.argv[1] != "releve"):
        sys.exit("usage : python scripts/page.py [etat|verifier|publier|recalculer|bilan|revue|noter|guide|regles|releve]")
    cmds[sys.argv[1]]()
