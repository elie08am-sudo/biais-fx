"""Le biais contre ce qui s'est passé : périodes, verdicts, statistiques.

Utilisé par page.py (publier, bilan, revue). La page fait les mêmes calculs en JavaScript pour pouvoir
aussi noter « Mon avis », gardé dans le navigateur ; les deux versions donnent les mêmes chiffres.

Règles de mesure :
1. Un biais n'est jugé que sur ce qui se passe APRÈS lui. Les fixings de la BCE datent de 14 h 10 environ :
   un biais écrit avant 14 h compte à partir du fixing du jour, un biais écrit après, à partir du suivant.
2. Chaque échéance est jugée sur sa propre durée, par périodes qui ne se recouvrent pas : jour, semaine
   (lundi à lundi), deux semaines, mois, trimestre, semestre, année.
3. C'est le biais en vigueur au début de la période qui est jugé, face à la moyenne des 7 autres devises.
"""
import datetime as dt
import math

DEVISES = ["USD", "EUR", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD"]
HORIZONS = ["1j", "1s", "2s", "1m", "3m", "6m", "1a"]
FIXINGS = {"1j": 1, "1s": 5, "2s": 10, "1m": 21, "3m": 63, "6m": 126, "1a": 252}     # pour la référence naïve du cumul
ANCRE = dt.date(2026, 12, 28)          # un lundi : les périodes de deux semaines partent de là
HEURE_LIMITE = 14
POIDS = {"fort": 3, "moyen": 2, "faible": 1}


def effet(moment):
    """Premier jour dont le fixing suit la décision."""
    return moment.date() + dt.timedelta(days=0 if moment.hour < HEURE_LIMITE else 1)


# ---------------------------------------------------------------- périodes

def bornes(hid, d):
    """(premier jour, premier jour de la période suivante) de la période qui contient d."""
    if hid == "1j":
        return d, d + dt.timedelta(days=1)
    lundi = d - dt.timedelta(days=d.weekday())
    if hid == "1s":
        return lundi, lundi + dt.timedelta(days=7)
    if hid == "2s":
        deb = ANCRE + dt.timedelta(days=(lundi - ANCRE).days // 14 * 14)
        return deb, deb + dt.timedelta(days=14)
    pas = {"1m": 1, "3m": 3, "6m": 6, "1a": 12}[hid]
    m = (d.month - 1) // pas * pas + 1
    deb = dt.date(d.year, m, 1)
    return deb, dt.date(d.year + (m + pas > 12), (m + pas - 1) % 12 + 1, 1)


def niveau_au(points, jour):
    """Biais en vigueur au fixing d'un jour (texte ISO). points : [{date, niveau, effet?}] dans l'ordre."""
    n = None
    for p in points or []:
        if (p.get("effet") or p["date"]) > jour:
            break
        n = p["niveau"]
    return n


def periodes(hid, jours, debut):
    """[{id, fin, i0, i1, fini}] : i0 et i1 sont des rangs de fixings, debut le rang du premier biais."""
    premiers = []
    for i, d in enumerate(jours):
        b = bornes(hid, d)
        if not premiers or premiers[-1][0] != b[0]:
            premiers.append((b[0], b[1], i))
    res, report = [], None
    for k, (deb, fin, i0) in enumerate(premiers):
        fini = k + 1 < len(premiers)
        i1 = premiers[k + 1][2] if fini else len(jours) - 1
        if fini and i1 <= debut:
            continue
        if i0 < debut:
            if (fin - jours[debut]).days * 2 < (fin - deb).days:     # il en reste moins de la moitié : la période suivante l'absorbe
                if fini:
                    report = debut
                    continue
                deb, fin = bornes(hid, fin)
            i0 = debut
        if report is not None:
            i0, report = report, None
        if i1 > i0:
            res.append({"id": deb.isoformat(), "fin": fin.isoformat(), "i0": i0, "i1": i1, "fini": fini})
    return res


# ---------------------------------------------------------------- mesures

def paniers(usd, n):
    """{devise: [log du cours face à la moyenne des 7 autres]}"""
    ln = {d: [0.0] * n if d == "USD" else [math.log(x) for x in usd[d]] for d in DEVISES}
    return {d: [ln[d][i] - sum(ln[o][i] for o in DEVISES if o != d) / 7 for i in range(n)] for d in DEVISES}


def volatilite(p, i):
    """Écart type du mouvement quotidien sur les 120 fixings qui précèdent (40 au moins, sinon les 120 premiers)."""
    a, b = (max(1, i - 119), i) if i >= 40 else (1, min(120, len(p) - 1))
    x = [p[k] - p[k - 1] for k in range(a, b + 1)]
    m = sum(x) / len(x)
    return math.sqrt(sum((v - m) ** 2 for v in x) / len(x)) or 1e-9


def rangs(v):
    o = sorted(range(len(v)), key=lambda i: v[i])
    r, i = [0.0] * len(v), 0
    while i < len(o):
        j = i
        while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]:
            j += 1
        for k in range(i, j + 1):
            r[o[k]] = (i + j) / 2
        i = j + 1
    return r


def correlation_rang(a, b):
    """Corrélation de Spearman (« information coefficient » de rang) ; None sous 6 devises ou sans dispersion."""
    if len(a) < 6:
        return None
    x, y = rangs(a), rangs(b)
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sx, sy = sum((v - mx) ** 2 for v in x), sum((v - my) ** 2 for v in y)
    return sum((u - mx) * (v - my) for u, v in zip(x, y)) / math.sqrt(sx * sy) if sx and sy else None


def noter(hid, histos, jours, pan):
    """histos : {devise: points}. -> périodes, chacune avec ses lignes {d, n, mvt, z, naif, v}."""
    if len(jours) < 2:
        return []
    iso = [d.isoformat() for d in jours]
    premiers = sorted((p[0].get("effet") or p[0]["date"]) for p in histos.values() if p)
    if len(premiers) < 4:
        return []
    debut = next((i for i, d in enumerate(iso) if d >= premiers[3]), None)
    if debut is None:
        return []
    res = []
    for p in periodes(hid, jours, debut):
        i0, i1, lignes = p["i0"], p["i1"], []
        for d in DEVISES:
            n = niveau_au(histos.get(d), iso[i0])
            if n is None:
                continue
            m = pan[d][i1] - pan[d][i0]
            z = m / (volatilite(pan[d], i0) * math.sqrt(i1 - i0))
            av = pan[d][i0] - pan[d][max(0, i0 - (i1 - i0))]
            v = ("oui" if m * n > 0 else "non") if n else ("calme" if abs(z) < 1 else "manque")
            lignes.append({"d": d, "n": n, "mvt": (math.exp(m) - 1) * 100, "z": z, "naif": (av > 0) - (av < 0), "v": v})
        if lignes:
            res.append({**p, "l": lignes, "ic": correlation_rang([x["n"] for x in lignes], [x["mvt"] for x in lignes])})
    return res


T975 = [12.71, 4.30, 3.18, 2.78, 2.57, 2.45, 2.36, 2.31, 2.26, 2.23]


def bilan(per):
    """Statistiques des périodes closes. L'intervalle à 95 % traite chaque période comme UNE observation groupée :
    les 8 devises d'une même semaine ne sont pas 8 paris indépendants."""
    clos = [p for p in per if p["fini"]]
    paris = [[x for x in p["l"] if x["n"]] for p in clos]
    paris = [x for x in paris if x]
    tous = [x for p in paris for x in p]
    r = {"periodes": len(clos), "n": len(tous), "ok": sum(x["v"] == "oui" for x in tous)}
    if not tous:
        return r
    t = r["ok"] / len(tous)
    r["pct"] = t * 100
    r["gain"] = sum(x["mvt"] * (1 if x["n"] > 0 else -1) for x in tous) / len(tous)
    nv = [x for x in tous if x["naif"]]
    r["naif_pct"] = 100 * sum(x["naif"] * x["mvt"] > 0 for x in nv) / len(nv) if nv else None
    ic = [p["ic"] for p in clos if p["ic"] is not None]
    r["ic"] = sum(ic) / len(ic) if ic else None
    k = len(paris)
    if k >= 5:
        e = math.sqrt(sum((sum(x["v"] == "oui" for x in p) - t * len(p)) ** 2 for p in paris) * k / (k - 1)) / len(tous)
        q = T975[k - 2] if k <= 11 else 1.96 + 2.5 / (k - 1)
        r["bas"], r["haut"] = max(0, (t - q * e) * 100), min(100, (t + q * e) * 100)
    groupe = lambda f: {c: (sum(x["v"] == "oui" for x in g), len(g), sum(x["mvt"] * (1 if x["n"] > 0 else -1) for x in g) / len(g))  # noqa: E731
                        for c in sorted({f(x) for x in tous}) for g in [[x for x in tous if f(x) == c]]}
    r["force"], r["devise"] = groupe(lambda x: abs(x["n"])), groupe(lambda x: x["d"])
    return r


def canaux(notes, preuves):
    """Quels types de faits ont eu raison ? notes : {échéance: périodes}. preuves : lignes de preuves.csv."""
    par = {}
    for l in preuves:
        par.setdefault((l["devise"], l["horizon"]), {}).setdefault(l.get("effet") or l["date"], []).append(l)
    res = {}
    for hid, per in notes.items():
        for p in per:
            if not p["fini"]:
                continue
            for x in p["l"]:
                g = par.get((x["d"], hid), {})
                jour = max((e for e in g if e <= p["jour0"]), default=None)
                net = {}
                for l in g.get(jour, []):
                    c = net.setdefault(l["canal"].strip().lower(), {1: 0, -1: 0})
                    c[int(l["sens"])] += POIDS.get(l["poids"], 0)
                for c, s in net.items():
                    s = min(3, s[1]) - min(3, s[-1])
                    if s:
                        r = res.setdefault(c, [0, 0, 0.0])
                        g_ = x["mvt"] * (1 if s > 0 else -1)
                        r[0], r[1], r[2] = r[0] + (g_ > 0), r[1] + 1, r[2] + g_
    return sorted(({"nom": c, "ok": a, "n": n, "gain": round(g / n, 3)} for c, (a, n, g) in res.items()), key=lambda r: -r["n"])


def tout(grille, cours):
    """({échéance: périodes notées}, dates) à partir de site/grille.json et site/cours.json."""
    if not grille or not cours or not cours.get("dates"):
        return {h: [] for h in HORIZONS}
    jours = [dt.date.fromisoformat(d) for d in cours["dates"]]
    pan = paniers(cours["usd"], len(jours))
    cases, res = grille.get("cases") or {}, {}
    for h in HORIZONS:
        res[h] = noter(h, {d: ((cases.get(d) or {}).get(h) or {}).get("historique") or [] for d in DEVISES}, jours, pan)
        for p in res[h]:
            p["jour0"], p["jour1"] = cours["dates"][p["i0"]], cours["dates"][p["i1"]]
    return res
