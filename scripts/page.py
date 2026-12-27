"""Du raisonnement de Claude à la page web : contrôle, enregistrement, bilan.

    python scripts/page.py etat       # cases à remplir à ce passage, niveaux en place, réussite mesurée
    python scripts/page.py verifier   # relit sortie/publication.json et liste tout ce qui ne va pas
    python scripts/page.py publier    # écrit site/grille.json et site/cours.json (les cases refusées gardent l'ancienne version)
    python scripts/page.py bilan      # les biais passés ont-ils eu raison, par échéance, par devise et par canal ?

Fichiers à committer après « publier » : site/, grille_historique.csv, preuves.csv.
"""
import csv
import datetime as dt
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import DEVISES, NIVEAUX, SCORE_PAR_NOM, chemin, ecrire_json, lire_json  # noqa: E402

# (id, nom, rythme affiché, âge en jours à partir duquel la case est due, durée en jours, âge maximal d'un fait)
HORIZONS = [("1j", "1 jour", "chaque passage", 1, 1, 3), ("1s", "1 semaine", "chaque passage", 1, 7, 8),
            ("2s", "2 semaines", "chaque passage", 1, 14, 14), ("1m", "1 mois", "le dimanche", 7, 30, 35),
            ("3m", "3 mois", "le dimanche", 7, 91, 60), ("6m", "6 mois", "chaque mois", 31, 182, 100),
            ("1a", "1 an", "chaque mois", 31, 365, 130)]
H = {h[0]: h for h in HORIZONS}
FAITS_MINI = {"1j": 2, "1s": 4, "2s": 5, "1m": 6, "3m": 6, "6m": 6, "1a": 6}
NOMS = {"USD": "Dollar américain", "EUR": "Euro", "GBP": "Livre sterling", "JPY": "Yen", "CHF": "Franc suisse",
        "CAD": "Dollar canadien", "AUD": "Dollar australien", "NZD": "Dollar néo-zélandais"}
BANQUE_DEVISE = {"fed": "USD", "fomc": "USD", "bce": "EUR", "ecb": "EUR", "boe": "GBP", "boj": "JPY", "bns": "CHF", "snb": "CHF",
                 "boc": "CAD", "rba": "AUD", "rbnz": "NZD"}
POIDS = {"fort": 3, "moyen": 2, "faible": 1}
PLAFOND_CANAL, SEUIL_PANIER, COURT_MAX = 3, 4, 180
INTERDITS = re.compile(r"\b(selon|d'après)\b", re.I)
TECHNIQUE = re.compile(r"\b(RSI|MACD|Fibonacci|moyennes? mobiles?|chandeliers?|stochastique|ligne de tendance|surachet\w*|survend\w*)\b", re.I)
PAGES = {"CBOE, VIX": "https://www.cboe.com/tradable_products/vix/vix_historical_data/",      # séries lues mais jamais affichées sur la page
         "FRED SP500": "https://fred.stlouisfed.org/series/SP500", "FRED BAMLH0A0HYM2": "https://fred.stlouisfed.org/series/BAMLH0A0HYM2"}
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


AUJ = paris().date()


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


def niveau(x):
    if isinstance(x, (int, float)) and -3 <= x <= 3:
        return int(x)
    t = txt(x)
    if re.fullmatch(r"[+-]?[0-3]", t):
        return int(t)
    return SCORE_PAR_NOM.get(t.lower())


# ================================================================ barème

def total(faits):
    """Somme des poids, plafonnée à 3 par canal : trois faits qui passent par le même canal ne comptent pas triple."""
    par = {}
    for f in faits or []:
        k = cle(f.get("canal"))
        par[k] = par.get(k, 0) + POIDS.get(txt(f.get("poids")).lower(), 0)
    return sum(min(PLAFOND_CANAL, v) for v in par.values())


def calculer(case):
    """(poids pour, poids contre, niveau calculé). Convention personnelle : solde 0 ou 1 -> 0, 2 à 3 -> 1, 4 à 6 -> 2, 7 et plus -> 3."""
    p, c = total(case.get("pour")), total(case.get("contre"))
    s = abs(p - c)
    n = 0 if s <= 1 else 1 if s <= 3 else 2 if s <= 6 else 3
    return p, c, n if p > c else -n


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
    n = niveau(c.get("niveau"))
    if n is None:
        err.append("« niveau » doit être un des 7 degrés")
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
                err.append(f"{ou} : « poids » doit être fort, moyen ou faible")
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
    if n is not None and not err:
        p, k, calc = calculer(c)
        if abs(n - calc) >= 2:
            err.append(f"le calcul donne {NIVEAUX[calc]} (pour {p}, contre {k}) mais la case dit {NIVEAUX[n]} : un poids est faux, ou le niveau l'est")
        elif n != calc and not txt(c.get("maintien")):
            err.append(f"le calcul donne {NIVEAUX[calc]} (pour {p}, contre {k}) : aligne le niveau, ou justifie l'écart d'un cran dans « maintien »")
        if ancienne and hid != "1j" and int(ancienne["niveau"]) != n and not txt(c.get("changement")):
            err.append(f"le biais passe de {NIVEAUX[int(ancienne['niveau'])]} à {NIVEAUX[n]} : nomme le fait nouveau dans « changement »")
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
    for dev in DEVISES:
        for hid, hnom, _, du, _, _ in HORIZONS:
            v = (vc.get(dev) or {}).get(hid)
            if hid not in (cases.get(dev) or {}) and (not v or age(v.get("maj")) >= du):
                avis.append(f"{dev} {hnom} : case due et absente")
    # Le panier : un biais se mesure face aux 7 autres devises, donc les 8 se compensent
    for hid, hnom, *_ in HORIZONS:
        ns = [niveau(((bonnes.get(d) or {}).get(hid) or (vc.get(d) or {}).get(hid) or {}).get("niveau")) for d in DEVISES]
        if None not in ns and abs(sum(ns)) >= SEUIL_PANIER and not txt((pub.get("coherence") or {}).get(hid)):
            avis.append(f"{hnom} : la somme des 8 biais vaut {sum(ns):+d}. Trop de devises {'montent' if sum(ns) > 0 else 'baissent'} en même temps : "
                        f"cherche celle qui en est la contrepartie, ou explique dans coherence.{hid}")
    # Courte échéance opposée au fond
    for dev in DEVISES:
        g = {h: niveau(((bonnes.get(dev) or {}).get(h) or (vc.get(dev) or {}).get(h) or {}).get("niveau")) for h in ("1j", "1m")}
        if None not in g.values() and abs(g["1j"] - g["1m"]) >= 3 and g["1j"] * g["1m"] < 0:
            avis.append(f"{dev} : 1 jour ({g['1j']:+d}) et 1 mois ({g['1m']:+d}) s'opposent. Nomme l'événement du jour dans « resume »")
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
    """Ne garde que les changements de niveau ; deux revues le même jour : la dernière l'emporte."""
    par = {txt(h["date"])[:10]: int(h["niveau"]) for h in hist if txt(h.get("date")) and h.get("niveau") is not None}
    res = []
    for d in sorted(par):
        if not res or res[-1]["niveau"] != par[d]:
            res.append({"date": d, "niveau": par[d]})
    return res


def amorce_2s(dev):
    """Départ de l'historique « 2 semaines » : les biais publiés par la version Discord du bot (historique.csv)."""
    pts = []
    for l in lire_csv("historique.csv"):
        d, n, avant = jour(l.get("date")), niveau(l.get("nouveau")), niveau(l.get("ancien"))
        if txt(l.get("devise")) == dev and d and n is not None:
            if not pts and avant is not None and d.isoformat() > "2026-12-05":
                pts.append({"date": "2026-12-05", "niveau": avant})
            pts.append({"date": d.isoformat(), "niveau": n})
    return pts


def ecrire_cours():
    """site/cours.json : fixings BCE de 400 jours, en dollars par unité. En cas de panne, l'ancien fichier reste."""
    import valeur
    jours = valeur.bce_historique(AUJ - dt.timedelta(days=400))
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


def cmd_verifier():
    bonnes, err, avis = controler(*charger())
    print(f"{sum(len(x) for x in bonnes.values())} case(s) valides.")
    for titre, l in (("À CORRIGER (la case ne sera pas publiée)", err), ("À REVOIR", avis)):
        if l:
            print(f"\n{titre} : {len(l)}\n" + "\n".join(f"- {x}" for x in l))
    sys.exit(3 if err else 0)


def cmd_publier():
    pub, vieille = charger()
    bonnes, err, avis = controler(pub, vieille)
    vc, auj, cases, histo, preuves = vieille.get("cases") or {}, AUJ.isoformat(), {}, [], []
    for dev in DEVISES:
        cases[dev] = {}
        for hid, _, _, du, _, _ in HORIZONS:
            neuve, v = (bonnes.get(dev) or {}).get(hid), (vc.get(dev) or {}).get(hid)
            if neuve is None:
                if v:
                    cases[dev][hid] = {**v, "perime": age(v.get("maj")) >= du}
                continue
            n = niveau(neuve["niveau"])
            p, c, _ = calculer(neuve)
            hist = points(((v or {}).get("historique") or (amorce_2s(dev) if hid == "2s" else [])) + [{"date": auj, "niveau": n}])
            faits = lambda s: [{k: f[k] for k in ("fait", "mecanisme", "poids", "canal", "source", "lien", "date", "donnee") if txt(f.get(k))} for f in neuve[s]]  # noqa: E731,B023
            cases[dev][hid] = {**{k: txt(neuve.get(k)) for k in ("court", "resume", "pas_plus_haut", "pas_plus_bas", "bascule", "maintien", "changement") if txt(neuve.get(k))},
                               "moteurs": [{"nom": txt(m["nom"]), "preuve": txt(m["preuve"])} for m in neuve["moteurs"] if txt(m.get("nom"))],
                               "pour": faits("pour"), "contre": faits("contre"), "poids": [p, c], "niveau": n, "maj": auj, "depuis": hist[-1]["date"],
                               "historique": hist, "perime": False}
            histo.append({"date": auj, "devise": dev, "horizon": hid, "niveau": n, "pour": p, "contre": c, "court": txt(neuve["court"])})
            preuves += [{"date": auj, "devise": dev, "horizon": hid, "sens": 1 if s == "pour" else -1, "poids": f["poids"], "canal": f["canal"], "fait": f["fait"],
                         "date_fait": f["date"], "source": f["source"], "lien": f.get("lien"), "donnee": f.get("donnee")} for s in ("pour", "contre") for f in neuve[s]]
    tx, refus = taux(pub, vieille.get("taux"))
    ecrire_json(GRILLE, {"maj": paris().isoformat(timespec="minutes"), "horizons": [{"id": h[0], "nom": h[1], "cadence": h[2]} for h in HORIZONS],
                         "devises": [{"code": d, "nom": NOMS[d]} for d in DEVISES], "cases": cases, "taux": tx, "agenda": agenda(pub, vieille.get("agenda"))})
    if histo:
        faites = {(l["devise"], l["horizon"]) for l in histo}
        garde = lambda nom: [l for l in lire_csv(nom) if l["date"] != auj or (l["devise"], l["horizon"]) not in faites]  # noqa: E731
        ecrire_csv("grille_historique.csv", ["date", "devise", "horizon", "niveau", "pour", "contre", "court"], garde("grille_historique.csv") + histo)
        ecrire_csv("preuves.csv", ["date", "devise", "horizon", "sens", "poids", "canal", "fait", "date_fait", "source", "lien", "donnee"], garde("preuves.csv") + preuves)
    try:
        ecrire_cours()
        cours = "à jour"
    except Exception as e:  # noqa: BLE001 : la page garde ses anciens cours
        cours = f"ÉCHEC ({e}), anciens cours gardés"
    vides = [f"{d} {h[1]}" for d in DEVISES for h in HORIZONS if h[0] not in cases[d]]
    print(f"{len(histo)} case(s) publiées, {len(vides)} vide(s){' : ' + ', '.join(vides) if vides else ''}. Cours : {cours}. Réunions : {', '.join(sorted(tx)) or 'aucune'}.")
    if err or refus:
        print(f"\nREFUSÉ : {len(err + refus)}\n" + "\n".join(f"- {x}" for x in err + refus))
    if avis:
        print(f"\n{len(avis)} point(s) à revoir, listés par « verifier ».")
    sys.exit(3 if err or refus else 0)


# ================================================================ état et bilan

def lire_cours():
    j = lire_json(os.path.join("site", "cours.json"))
    if not j:
        return [], {}
    return [dt.date.fromisoformat(d) for d in j["dates"]], {**j["usd"], "USD": [1.0] * len(j["dates"])}


def variation(usd, dev, i, k):
    """Variation de la devise face à la moyenne des 7 autres entre deux fixings, en %."""
    r = {d: usd[d][k] / usd[d][i] - 1 for d in DEVISES}
    return sum(((1 + r[dev]) / (1 + r[o]) - 1) * 100 for o in DEVISES if o != dev) / 7


def suivre(jours, usd, evenements, duree):
    """evenements : [(date, devise, sens, poids d'une observation)] -> réussite, variation moyenne dans le sens du biais."""
    ok = n = 0
    gain, indep = 0.0, {}
    for d, dev, sens in evenements:
        avant = [i for i, j in enumerate(jours) if j <= d]
        apres = [i for i, j in enumerate(jours) if j >= d + dt.timedelta(days=duree)]
        if not avant or not apres or apres[0] <= avant[-1]:
            continue
        v = variation(usd, dev, avant[-1], apres[0]) * sens
        n, ok, gain = n + 1, ok + (v > 0), gain + v
        indep.setdefault(dev, []).append(d)
    if not n:
        return None
    # observations vraiment distinctes : au plus une par durée d'échéance et par devise
    distinctes = 0
    for l in indep.values():
        fin = None
        for d in sorted(set(l)):
            if fin is None or d >= fin:
                distinctes, fin = distinctes + 1, d + dt.timedelta(days=duree)
    return {"reussite_pct": round(100 * ok / n), "observations": n, "distinctes": distinctes, "variation_moyenne_pct": round(gain / n, 2)}


def cmd_bilan(silencieux=False):
    jours, usd = lire_cours()
    histo, res = lire_csv("grille_historique.csv"), {"par_echeance": {}, "par_devise": {}, "par_canal": {}, "reference_naive": {}}
    if jours and histo:
        for hid, _, _, _, duree, _ in HORIZONS:
            ev = [(jour(l["date"]), l["devise"], 1 if int(l["niveau"]) > 0 else -1) for l in histo if l["horizon"] == hid and int(l["niveau"])]
            r = suivre(jours, usd, ev, duree)
            if r:
                res["par_echeance"][hid] = r
                naif = []
                for d, dev, _ in ev:           # même sens que la période précédente de même durée
                    av = [i for i, j in enumerate(jours) if j <= d]
                    deb = [i for i, j in enumerate(jours) if j <= d - dt.timedelta(days=duree)]
                    if av and deb and av[-1] > deb[-1]:
                        naif.append((d, dev, 1 if variation(usd, dev, deb[-1], av[-1]) > 0 else -1))
                res["reference_naive"][hid] = suivre(jours, usd, naif, duree)
        for dev in DEVISES:
            r = suivre(jours, usd, [(jour(l["date"]), dev, 1 if int(l["niveau"]) > 0 else -1) for l in histo
                                    if l["devise"] == dev and l["horizon"] == "1s" and int(l["niveau"])], 7)
            if r:
                res["par_devise"][dev] = r
        par = {}
        for l in lire_csv("preuves.csv"):
            if l["poids"] in ("fort", "moyen") and l["horizon"] in ("1s", "2s", "1m"):
                par.setdefault((cle(l["canal"]), l["canal"], l["horizon"]), []).append((jour(l["date"]), l["devise"], int(l["sens"])))
        for (_, nom, hid), ev in par.items():
            r = suivre(jours, usd, ev, H[hid][4])
            if r and r["distinctes"] >= 5:
                res["par_canal"][f"{nom} ({hid})"] = r
        res["par_canal"] = dict(sorted(res["par_canal"].items(), key=lambda x: x[1]["reussite_pct"]))
    res["lecture"] = "Sous 20 observations distinctes, un pourcentage ne prouve rien. Une référence naïve aussi bonne que le biais veut dire que le biais n'apporte rien."
    if not silencieux:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    return res


def cmd_etat():
    g = lire_json(GRILLE, {}) or {}
    vc, dues = g.get("cases") or {}, {}
    print(f"{AUJ:%d/%m/%Y}, dernière publication : {txt(g.get('maj'))[:16] or 'jamais'}\n")
    print("| devise | " + " | ".join(h[1] for h in HORIZONS) + " |\n" + "|---" * 8 + "|")
    for d in DEVISES:
        l = []
        for hid, _, _, du, _, _ in HORIZONS:
            v = (vc.get(d) or {}).get(hid)
            if not v or age(v["maj"]) >= du:
                dues.setdefault(hid, []).append(d)
            l.append("vide" if not v else f"{v['niveau']:+d} depuis {v['depuis'][8:10]}/{v['depuis'][5:7]}, revu il y a {age(v['maj'])} j")
        print(f"| {d} | " + " | ".join(l) + " |")
    print("\nCases dues : " + (" · ".join(f"{h[1]} ({'les 8' if len(dues[h[0]]) == 8 else ', '.join(dues[h[0]])})" for h in HORIZONS if h[0] in dues) or "aucune"))
    b = cmd_bilan(True)
    if b["par_echeance"]:
        print("Réussite mesurée : " + " · ".join(f"{h} {r['reussite_pct']} % ({r['distinctes']} distinctes)" for h, r in b["par_echeance"].items()))


if __name__ == "__main__":
    cmds = {"etat": cmd_etat, "verifier": cmd_verifier, "publier": cmd_publier, "bilan": cmd_bilan}
    if len(sys.argv) != 2 or sys.argv[1] not in cmds:
        sys.exit("usage : python scripts/page.py [etat|verifier|publier|bilan]")
    cmds[sys.argv[1]]()
