#!/usr/bin/env python3
"""Le biais 1 jour donne-t-il le sens de la séance ? Écrit site/seance.json.

La séance est encadrée par deux relevés officiels et gratuits : le cours de la RBA à 16 h à Sydney (6 h à Paris l'hiver,
8 h l'été) et celui de la Fed à midi à New York (18 h à Paris). Le biais jugé est celui connu avant le premier.
La Fed publie le lundi soir pour la semaine passée : le résultat a donc jusqu'à une semaine de retard."""
import csv, datetime as dt, io, math, os, re, sys

import mesures
from commun import DEVISES, ecrire_json, lire_json
from sources import date_de, nombre, texte

RBA = "https://www.rba.gov.au/statistics/tables/csv/f11.1-data.csv"
FED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}&cosd={}"
COLS = {"USD": r"=\s*USD|united states dollar", "EUR": r"=\s*EUR|euro", "GBP": r"=\s*(GBP|UKP)|pound", "JPY": r"=\s*JPY|yen",
        "CHF": r"=\s*CHF|swiss", "CAD": r"=\s*CAD|canadian", "NZD": r"=\s*NZD|new zealand"}
DEX = {"EUR": ("DEXUSEU", 1), "GBP": ("DEXUSUK", 1), "AUD": ("DEXUSAL", 1), "NZD": ("DEXUSNZ", 1),
       "JPY": ("DEXJPUS", -1), "CHF": ("DEXSZUS", -1), "CAD": ("DEXCAUS", -1)}
# Fiabilité du sens de la séance à partir de laquelle chaque façon de trader couvre ses coûts (etudes/seance_2012_2022.py)
SEUILS = [["Tenir la séance, stop 44 pips", 52.0], ["Stop 26 pips, cible 2 fois le risque", 52.8], ["Attendre un repli, stop 22 pips", 55.5],
          ["Stop 13 pips, cible 2 fois le risque", 58.7], ["Stop 13 pips, cible égale au risque", 69.4]]


def matin(brut):
    """{jour: {devise: log de sa valeur en dollars}} au relevé de la RBA."""
    lignes = list(csv.reader(io.StringIO(brut)))
    entete = [l for l in lignes[:14] if l and not date_de(l[0], "J")]
    col = {}
    for d, motif in COLS.items():
        for l in entete:
            i = next((i for i, t in enumerate(l) if i and re.search(motif, t, re.I)), None)
            if i:
                col[d] = i
                break
    if len(col) < 7:
        raise RuntimeError(f"colonnes RBA introuvables : {sorted(set(COLS) - set(col))}")
    res = {}
    for l in lignes:
        j = date_de(l[0], "J") if l else None
        x = {d: nombre(l[i]) for d, i in col.items() if len(l) > i} if j else {}
        if len(x) == 7 and all(v and v > 0 for v in x.values()):
            res[j] = {"USD": 0.0, "AUD": math.log(x["USD"]), **{d: math.log(x["USD"] / x[d]) for d in x if d != "USD"}}
    return res


def soir(depuis):
    """La même chose au relevé de la Fed."""
    s = {}
    for d, (code, sens) in DEX.items():
        for l in csv.reader(io.StringIO(texte(FED.format(code, depuis.isoformat())))):
            j, v = date_de(l[0], "J") if len(l) > 1 else None, nombre(l[1]) if len(l) > 1 else None
            if j and v:
                s.setdefault(j, {"USD": 0.0})[d] = sens * math.log(v)
    return {j: x for j, x in s.items() if len(x) == 8}


def mouvements(a, b):
    """{jour: {devise: mouvement de la séance face aux sept autres}}. Un écart invraisemblable (> 8 %) est une erreur de relevé."""
    res = {}
    for j in sorted(set(a) & set(b)):
        m = {d: b[j][d] - a[j][d] for d in DEVISES}
        if max(abs(v) for v in m.values()) < .08:
            t = sum(m.values())
            res[j] = {d: m[d] - (t - m[d]) / 7 for d in DEVISES}
    return res


def juger(scores, mvt):
    """scores : {jour: {devise: score 1 jour}}. Part dans le bon sens, intervalle à 95 % groupé par jour, gain moyen en %."""
    par = []
    for j in sorted(set(scores) & set(mvt)):
        l = [(scores[j][d], mvt[j][d]) for d in DEVISES if scores[j].get(d) is not None and mesures.niveau(scores[j][d]) and mvt[j][d]]
        if l:
            par.append((j, sum(s * m > 0 for s, m in l), len(l), sum(math.copysign(1, s) * m for s, m in l)))
    n = sum(p[2] for p in par)
    if not n:
        return {"n": 0, "jours": 0}
    p = sum(x[1] for x in par) / n
    r = {"n": n, "ok": sum(x[1] for x in par), "jours": len(par), "pct": round(100 * p, 1), "gain": round(100 * sum(x[3] for x in par) / n, 3),
         "depuis": par[0][0].isoformat(), "jusque": par[-1][0].isoformat()}
    if len(par) >= 20:
        e = 1.96 * math.sqrt(sum((x[1] - p * x[2]) ** 2 for x in par)) / n * 100
        r["bas"], r["haut"] = round(100 * p - e, 1), round(100 * p + e, 1)
    return r


def anciens(mvt):
    """Scores 1 jour des mesures seules, avec les seules données publiées avant la séance."""
    j = lire_json(os.path.join("donnees", "series.json"), None) or {}
    s = mesures.Series({c: {dt.date.fromordinal(o): v for o, v in l} for c, l in j.get("series", {}).items()}, passe=True)
    return {d: m for d in mvt for m in [mesures.calculer_une(s, d, "1j")] if m}


def directs(part):
    j = lire_json(os.path.join("site", "scores.json"), {}) or {}
    l = (j.get(part) or {}).get("1j") or []
    return {dt.date.fromisoformat(e): dict(zip(j["devises"], x)) for e, x in zip(j.get("dates", []), l) if x}


def main():
    auj, nom = dt.date.today(), os.path.join("site", "seance.json")
    vieux = lire_json(nom, {}) or {}
    if vieux.get("jusque") and (auj - dt.date.fromisoformat(vieux["jusque"])).days < 8 and "--force" not in sys.argv:
        return print("séance : déjà à jour, prochain relevé de la Fed lundi soir")
    a = matin(texte(RBA))
    mvt = mouvements(a, soir(min(a)))
    if len(mvt) < 60:
        raise RuntimeError(f"{len(mvt)} séances communes seulement")
    r = {"le": auj.isoformat(), "depuis": min(mvt).isoformat(), "jusque": max(mvt).isoformat(), "passe": juger(anciens(mvt), mvt),
         "direct": {p: juger(directs(p), mvt) for p in ("s", "m", "f")}, "seuils": SEUILS}
    ecrire_json(nom, r)
    p = r["passe"]
    print(f"séance : {len(mvt)} jours du {r['depuis']} au {r['jusque']} · mesures seules {p.get('pct')} % [{p.get('bas')} ; {p.get('haut')}] sur {p['n']} · en direct {r['direct']['s']}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001 : un plus, jamais un arrêt du passage
        print(f"séance : non mesurée ({type(e).__name__} : {e})")
