"""Le score chiffré de chaque devise, sur chaque échéance, face aux 7 autres.

    python scripts/mesures.py          # affiche les mesures du passage (après « sources.py collecter »)

Principe : une fiche de score par facteurs, comme en publient les banques et les gérants (METHODE.md, section 4 ter).
Chaque mesure compare les 8 devises entre elles, en écarts types bornés à ±2, puis les mesures sont additionnées avec un
poids propre à l'échéance et divisées par la racine de la somme des carrés des poids (l'écart type d'une somme de scores
indépendants) : une échéance qui compte dix mesures n'écrase donc pas ses écarts face à une échéance qui en compte trois. La somme des 8 scores vaut toujours zéro : il y a donc toujours une devise la plus forte et
une plus faible, et la taille des scores dit si l'écart entre elles veut dire quelque chose.

sources.py appelle « calculer » à chaque collecte (donnees/mesures.json) et « tester » une fois par semaine
(site/test.json) : les mêmes mesures, rejouées sur le passé avec les seules données déjà publiées à chaque date.
Les poids, les planchers et les sensibilités sont des conventions personnelles, jamais ajustés sur le résultat du test.
"""
import bisect
import datetime as dt
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import journal  # noqa: E402
from commun import DEVISES, ecrire_json, lire_json  # noqa: E402

HZ = ["1j", "1s", "2s", "1m", "3m", "6m", "1a"]
HZ_SCALP = ["1j", "2j", "3j"]                  # page scalping (scalp.py) : mêmes mesures, même échelle
ECHELLE, PLAFOND, COUVERTURE = 22, 50, .6      # points pour un écart type de la somme ; plafond ; part minimale des mesures attendues
PAR_POINT, PLAFOND_FAITS = 8, 50              # un point de fait (faible 1, moyen 2, fort 3) ; plafond de la part des faits
SEUILS = (8, 28, 56)                          # |score| : un fait faible ; plus d'un fait fort ; deux faits forts et davantage. En dessous de 8, neutre
MARGE = 3                                     # un niveau ne change que si le score passe le seuil de 3 points (anti-bruit)
NBFIX = {"1j": 1, "2j": 2, "3j": 3, "1s": 5, "2s": 10, "1m": 21, "3m": 63, "6m": 126, "1a": 252}
FREQ = {"taux2": "J", "taux10": "J", "directeur": "J", "vix": "J", "brent": "J", "position": "S"}       # le reste est mensuel
RETARD = {"J": 1, "S": 4, "M": 45}            # jours entre la date d'une donnée et sa publication, pour le test sur le passé
PERIME = {"J": 14, "S": 24, "M": 125}         # au-delà, la donnée ne compte plus
RISQUE = {"JPY": -1, "CHF": -.7, "USD": -.5, "EUR": -.1, "GBP": .3, "CAD": .4, "AUD": 1, "NZD": .9}
PETROLE = {"CAD": 1, "JPY": -.6, "EUR": -.4, "CHF": -.2}

# id : (nom, familles de données déjà comptées ici, {échéance: poids}, utilisable dans le test sur le passé)
MESURES = {
    "taux": ("Taux à 2 ans, variation", ("taux2",), {"1j": 1, "2j": 1, "3j": 1, "1s": 1, "2s": 1, "1m": 1, "3m": .5}, True),
    "attentes": ("Pricing de la banque centrale, variation", ("reunions", "pricing3m"), {"1j": 1, "2j": 1, "3j": 1, "1s": 1, "2s": 1}, False),
    "cycle": ("Mouvements de taux attendus", ("pricing3m", "pricing6m"), {"1m": .5, "3m": 1, "6m": 1}, False),
    "portage": ("Taux directeur", ("directeur", "taux3m"), {"3j": .5, "1s": .5, "2s": .5, "1m": 1, "3m": 1, "6m": 1, "1a": .5}, True),
    "pente": ("Pente de la courbe", ("taux10", "pente"), {"1m": .5, "3m": .5, "6m": .5}, True),
    "risque": ("Climat de risque", ("vix", "sp500", "highyield", "nfci", "stress_ofr", "ciss"), {"1j": 1, "2j": 1, "3j": 1, "1s": 1, "2s": .5, "1m": .5}, True),
    "petrole": ("Pétrole", ("brent", "wti"), {"1j": .5, "2j": .5, "3j": .5, "1s": .5, "2s": .5, "1m": .5, "3m": .5}, True),
    "metaux": ("Métaux", ("fer", "cuivre", "rba_matieres"), {"1m": .5, "3m": .5}, True),
    "valeur_ct": ("Écart à la juste valeur", (), {"1s": .5, "2s": 1, "1m": .5}, False),
    "positions": ("Position extrême des fonds", ("position",), {"2s": .5, "1m": 1}, True),
    "inflation": ("Inflation sous-jacente", ("core", "infl"), {"3m": 1, "6m": 1}, True),
    "chomage": ("Chômage, tendance", ("chom",), {"1m": .5, "3m": .5, "6m": .5, "1a": .5}, True),
    "confiance": ("Confiance des entreprises, tendance", ("ent",), {"1m": .5, "3m": .5, "6m": .5}, True),
    "avance": ("Indicateur avancé, tendance", ("cli",), {"3m": .5, "6m": .5, "1a": .5}, False),
    "croissance": ("Croissance prévue", ("pib",), {"6m": 1, "1a": 1}, False),
    "reel": ("Change réel", ("reer",), {"6m": .5, "1a": 1}, True),
    "ppa": ("Parité de pouvoir d'achat", ("ppa",), {"1a": 1}, False),
}


# ================================================================ accès aux séries

class Series:
    """Séries datées, lues comme on aurait pu les lire le jour t : passe=True retarde chaque donnée de son délai de publication."""

    def __init__(self, brut, passe=False):
        self.s, self.passe = {}, passe
        for c, x in brut.items():
            k = sorted(d for d, v in x.items() if v is not None)
            if k:
                self.s[c] = ([d.toordinal() for d in k], [x[d] for d in k])

    def freq(self, cle):
        return FREQ.get(cle.rsplit("_", 1)[0], FREQ.get(cle, "M"))

    def pos(self, cle, t, age=None):
        """Position de la dernière observation connue le jour t, ou None si elle est périmée."""
        if cle not in self.s:
            return None
        k, f = self.s[cle][0], self.freq(cle)
        lim = t.toordinal() - (RETARD[f] if self.passe else 0)
        i = bisect.bisect_right(k, lim) - 1
        return i if i >= 0 and t.toordinal() - k[i] <= (age or PERIME[f]) + (RETARD[f] if self.passe else 0) else None

    def v(self, cle, t):
        i = self.pos(cle, t)
        return None if i is None else self.s[cle][1][i]

    def jour(self, cle, t):
        i = self.pos(cle, t)
        return None if i is None else dt.date.fromordinal(self.s[cle][0][i]).isoformat()

    def var(self, cle, t, n, log=False):
        """Variation sur n jours, comptés depuis la dernière observation. Une variation d'une semaine doit être fraîche."""
        i = self.pos(cle, t, 7 if n <= 7 else None)
        if i is None:
            return None
        k, v = self.s[cle]
        j = bisect.bisect_right(k, k[i] - n) - 1
        if j < 0 or k[i] - k[j] > 2 * n + 40:
            return None
        if log:
            return math.log(v[i] / v[j]) if v[i] > 0 and v[j] > 0 else None
        return v[i] - v[j]

    def centile(self, cle, t, jours=1095):
        i = self.pos(cle, t)
        if i is None:
            return None
        k, v = self.s[cle]
        f = v[bisect.bisect_left(k, k[i] - jours):i + 1]
        return 100 * sum(x <= v[i] for x in f) / len(f) if len(f) >= 50 else None


def reconstituer(site):
    """Séries minimales tirées de site/donnees.json (valeur et variations), pour les sources en panne aujourd'hui."""
    res = {}
    for c, x in ((site or {}).get("series") or {}).items():
        if not x.get("j"):
            continue
        j = dt.date.fromisoformat(x["j"])
        s = {j: x["v"]}
        for nom, n in (("1s", 7), ("1m", 30), ("3m", 91), ("1a", 365)):
            if x["c"].get(nom) is not None:
                s[j - dt.timedelta(days=n)] = x["v"] / (1 + x["c"][nom] / 100) if x.get("pc") else x["v"] - x["c"][nom]
        res[c] = s
    return res


# ================================================================ mesures

borner = lambda x, m: max(-m, min(m, x))  # noqa: E731
fr = lambda x, d: f"{x:+.{d}f}".replace(".", ",").replace("-", "−")  # noqa: E731


def comparer(x, plancher, sens=1):
    """{devise: valeur} -> écarts types face aux autres, bornés à ±2. Le plancher évite de grossir des écarts minuscules."""
    x = {d: v for d, v in x.items() if v is not None}
    if len(x) < 4:
        return {}
    m = sum(x.values()) / len(x)
    e = math.sqrt(sum((v - m) ** 2 for v in x.values()) / len(x))
    return {d: borner(sens * (v - m) / max(e, plancher), 2) for d, v in x.items()}


def une(mid, h, t, s, ext):
    """({devise: écart type}, {devise: texte}, {devise: date}) d'une mesure."""
    long = {"1j": 7, "2j": 7, "3j": 7, "1s": 7, "2s": 30, "1m": 30, "3m": 91, "6m": 91, "1a": 365}[h]
    par = lambda f: {d: f(d) for d in DEVISES}  # noqa: E731
    dates = lambda *fams: par(lambda d: next((s.jour(f"{f}_{d}", t) for f in fams if s.jour(f"{f}_{d}", t)), None))  # noqa: E731
    duree = {7: "sur une semaine", 30: "sur un mois", 91: "sur trois mois", 365: "sur un an"}
    if mid == "taux":
        quel = {}
        def f(d):  # noqa: E306
            for fam in ("taux2", "taux10") if long == 7 else ("taux2", "taux10", "taux3m", "directeur"):
                if fam == "taux10" and s.freq(f"{fam}_{d}") == "J" and f"{fam}_{d}" in s.s and len(s.s[f"{fam}_{d}"][0]) > 3 \
                        and s.s[f"{fam}_{d}"][0][-1] - s.s[f"{fam}_{d}"][0][-2] > 20:
                    continue                                        # rendement mensuel (NZD) : pas de variation hebdomadaire
                x = s.var(f"{fam}_{d}", t, long)
                if x is not None:
                    quel[d] = fam
                    return x
        x, nom = par(f), {"taux2": "", "taux10": ", à 10 ans", "taux3m": ", interbancaire 3 mois", "directeur": ", taux directeur"}
        return comparer(x, {7: .08, 30: .15, 91: .25}[long]), {d: f"{fr(v, 2)} point {duree[long]}{nom[quel[d]]}" for d, v in x.items() if v is not None}, {d: s.jour(f"{f_}_{d}", t) for d, f_ in quel.items()}
    if mid == "attentes":
        x = par(lambda d: None if (p := ext["pricing"].get(d, {})).get("3m") is None or p.get("3m_avant") is None else p["3m"] - p["3m_avant"])
        return comparer(x, 5), {d: f"{fr(v, 0)} pb en une semaine" for d, v in x.items() if v is not None}, {}
    if mid == "cycle":
        x = par(lambda d: (p := ext["pricing"].get(d, {})).get("6m" if h == "6m" and "6m" in p else "3m"))
        return comparer(x, 15), {d: f"{fr(v, 0)} pb attendus" for d, v in x.items() if v is not None}, {}
    if mid == "portage":
        x = par(lambda d: s.v(f"directeur_{d}", t) if s.v(f"directeur_{d}", t) is not None else s.v(f"taux3m_{d}", t))
        return comparer(x, 1), {d: f"{v:.2f} %".replace(".", ",").replace("-", "−") for d, v in x.items() if v is not None}, dates("directeur", "taux3m")
    if mid == "pente":
        def f(d):
            a, b = s.v(f"taux10_{d}", t), s.v(f"directeur_{d}", t)
            return None if a is None or b is None else a - b
        x = par(f)
        return comparer(x, .5, -1), {d: f"10 ans à {fr(v, 2)} point du taux directeur" for d, v in x.items() if v is not None}, dates("taux10")
    if mid in ("risque", "petrole"):
        cle, sens, ech = ("vix", RISQUE, {7: .15, 30: .25, 91: .35}) if mid == "risque" else ("brent", PETROLE, {7: .06, 30: .12, 91: .2})
        v = s.var(cle, t, long, log=True)
        if v is None:
            return {}, {}, {}
        k = borner((-v if mid == "risque" else v) / ech[long], 2)
        x = par(lambda d: k * sens.get(d, 0))
        m = sum(x.values()) / 8
        tx = f"{'VIX' if mid == 'risque' else 'Brent'} {fr((math.exp(v) - 1) * 100, 0)} % {duree[long]}"
        return {d: v - m for d, v in x.items()}, {d: tx for d in DEVISES}, {d: s.jour(cle, t) for d in DEVISES}
    if mid == "metaux":
        l = [v for v in (s.var(c, t, long, log=True) for c in ("fer", "cuivre")) if v is not None]
        if not l:
            return {}, {}, {}
        v = sum(l) / len(l)
        x = par(lambda d: borner(v / {30: .07, 91: .12}[long], 2) * {"AUD": 1, "NZD": .2, "CAD": .2}.get(d, 0))
        m = sum(x.values()) / 8
        return {d: v - m for d, v in x.items()}, {d: f"fer et cuivre {fr((math.exp(v) - 1) * 100, 0)} % {duree[long]}" for d in DEVISES}, {d: s.jour("cuivre", t) for d in DEVISES}
    if mid == "valeur_ct":
        z = {l["devise"]: borner(-l["z"], 2) if l["r2"] >= .4 else 0 for l in ext["valeur"] if l.get("z") is not None}
        if len(z) < 4:
            return {}, {}, {}
        tx = {l["devise"]: f"{fr(l['ecart_pct'], 1)} % face au dollar, z {fr(l['z'], 1)}" for l in ext["valeur"] if l["devise"] in z}
        m = sum(z.values()) / 8                                     # mesurés face au dollar : le dollar vaut 0, puis on centre
        return {d: z.get(d, 0) - m for d in DEVISES if d in z or d == "USD"}, {**tx, "USD": "face aux autres"}, {}
    if mid == "positions":
        c = par(lambda d: s.centile(f"position_{d}", t))
        x = {d: 0 if v is None or 10 < v < 90 else -1.5 if v >= 90 else 1.5 for d, v in c.items()}
        m = sum(x.values()) / 8
        return {d: v - m for d, v in x.items()}, {d: f"centile {v:.0f} sur trois ans" for d, v in c.items() if v is not None}, dates("position")
    simple = {"inflation": (("core", "infl"), None, .5, 1, " % sur un an", 1), "chomage": (("chom",), 91, .2, -1, " point sur trois mois", 1),
              "confiance": (("ent",), 91, .4, 1, " sur trois mois", 2), "avance": (("cli",), 91, .3, 1, " sur trois mois", 2),
              "reel": (("reer",), None, 6, -1, " % de sa moyenne de dix ans", 1)}
    if mid in simple:
        fams, n, plancher, sens, suite, dec = simple[mid]
        def f(d):  # noqa: E306
            for fam in fams:
                x = s.v(f"{fam}_{d}", t) if n is None else s.var(f"{fam}_{d}", t, n)
                if x is not None:
                    return x
        x = par(f)
        tx = {d: (fr(v, dec) if mid != "inflation" else f"{v:.1f}".replace(".", ",")) + suite for d, v in x.items() if v is not None}
        return comparer(x, plancher, sens), tx, dates(*fams)
    if mid in ("croissance", "ppa"):
        x = par(lambda d: ext["an"].get(f"{'pib' if mid == 'croissance' else 'ppa'}_{d}"))
        return comparer(x, .4 if mid == "croissance" else 10, 1 if mid == "croissance" else -1), \
            {d: f"{v:.1f} %".replace(".", ",") if mid == "croissance" else f"{fr(v, 0)} % de la parité" for d, v in x.items() if v is not None}, {}
    raise KeyError(mid)


def echelle(h, carres, passe=False):
    """Points par unité de poids × écart type. Quand il manque trop de mesures, le score est réduit et non gonflé."""
    prevus = sum(m[2][h] ** 2 for m in MESURES.values() if h in m[2] and (m[3] or not passe))
    return ECHELLE / math.sqrt(max(carres, COUVERTURE * prevus))


def calculer(s, t, ext=None, passe=False, hz=HZ):
    """{échéance: {devise: {"pts": points, "l": [[id, valeur, points, date]]}}} le jour t. Une mesure absente pour une devise compte zéro."""
    res = {}
    for h in hz:
        lignes, total = {d: [] for d in DEVISES}, 0
        for mid, (_, _, poids, ancien) in MESURES.items():
            if h not in poids or (passe and not ancien):
                continue
            z, tx, dates = une(mid, h, t, s, ext or {"pricing": {}, "valeur": [], "an": {}})
            if len(z) < 4:
                continue
            total += poids[h] ** 2
            for d, v in z.items():
                lignes[d].append([mid, tx.get(d, ""), v * poids[h], dates.get(d)])
        if not total:
            continue
        k = echelle(h, total, passe)
        brut = {d: sum(x[2] for x in l) * k for d, l in lignes.items()}
        m = sum(brut.values()) / 8                                  # des mesures à trou ne se compensent pas tout à fait
        res[h] = {d: {"pts": round(borner(brut[d] - m, PLAFOND), 1), "l": [[a, b, round(c * k, 1), e] for a, b, c, e in lignes[d]]} for d in DEVISES}
    return res


# ================================================================ score et niveau

def niveau(score, avant=None):
    """Les 7 degrés, d'après le score. avant : niveau en place, quitté seulement si le seuil est passé de MARGE points."""
    deg = lambda x: (1 if x >= 0 else -1) * sum(abs(x) >= q for q in SEUILS)  # noqa: E731
    n = deg(score)
    if avant is not None and n != avant and abs(n - avant) == 1:
        if deg(score - MARGE) == avant or deg(score + MARGE) == avant:
            return avant
    return n


def assembler(mes, faits):
    """Une échéance. mes, faits : {devise: points}. -> {devise: score}, centré sur les 8 et borné à ±100."""
    x = {d: mes.get(d, 0) + borner(PAR_POINT * faits.get(d, 0), PLAFOND_FAITS) for d in DEVISES}
    m = sum(x.values()) / 8
    return {d: round(borner(x[d] - m, 100)) for d in DEVISES}


def deja_compte(donnee, h):
    """Un fait tiré d'une donnée déjà mesurée à cette échéance est montré, mais ne compte pas une seconde fois."""
    fam = donnee.rsplit("_", 1)[0] if donnee.rsplit("_", 1)[-1] in DEVISES else donnee
    return next((mid for mid, (_, fams, poids, _) in MESURES.items() if h in poids and (fam in fams or donnee in fams)), None) if donnee else None


# ================================================================ test sur le passé

def tester(brut, cours):
    """Les mesures dont l'historique existe, rejouées sur le passé. cours : {date: {devise: dollars}} des fixings.
    Le jour t, seules les données déjà publiées servent ; le mouvement jugé commence au fixing de t."""
    s, jours = Series(brut, passe=True), sorted(d for d, x in cours.items() if all(x.get(o) for o in DEVISES if o != "USD"))
    if len(jours) < 300:
        return None
    pan = journal.paniers({d: [cours[j][d] for j in jours] for d in DEVISES if d != "USD"}, len(jours))
    res, seules = {}, {}
    for h in HZ + HZ_SCALP[1:]:
        per, pas, ecarts = [], NBFIX[h], []
        for i in range(60, len(jours) - pas, pas):
            zs = ecarts_types(s, jours[i], h)
            for mid, z in zs.items():
                r = journal.correlation_rang([z.get(d, 0) for d in DEVISES], [pan[d][i + pas] - pan[d][i] for d in DEVISES])
                if r is not None and any(abs(v) > .05 for v in z.values()):
                    nets = [(v, pan[d][i + pas] - pan[d][i]) for d, v in z.items() if abs(v) >= .25]
                    seules.setdefault(mid, {}).setdefault(h, []).append((r, sum(v * m > 0 for v, m in nets), len(nets)))
            m = calculer_une(s, jours[i], h, zs)
            if not m:
                continue
            l = []
            for d, pts in m.items():
                mv = pan[d][i + pas] - pan[d][i]
                n, av = niveau(pts), pan[d][i] - pan[d][max(0, i - pas)]
                l.append({"d": d, "n": n, "s": pts, "mvt": (math.exp(mv) - 1) * 100, "z": 0, "naif": (av > 0) - (av < 0), "v": ("oui" if mv * n > 0 else "non") if n else "calme"})
            o = sorted(l, key=lambda x: -x["s"])
            ecarts.append(sum(x["mvt"] for x in o[:2]) / 2 - sum(x["mvt"] for x in o[-2:]) / 2)
            per.append({"fini": True, "l": l, "ic": journal.correlation_rang([x["s"] for x in l], [x["mvt"] for x in l]), "j": jours[i]})
        if len(per) < 8:
            continue
        b = journal.bilan(per)
        a = lambda x, n=1: None if x is None else round(x, n)  # noqa: E731
        res[h] = {"periodes": b["periodes"], "n": b["n"], "pct": a(b.get("pct")), "bas": a(b.get("bas")), "haut": a(b.get("haut")), "naif": a(b.get("naif_pct")),
                  "dev": {d: [sum(x["v"] == "oui" for x in g), len(g)] for d in DEVISES for g in [[x for p in per for x in p["l"] if x["d"] == d and x["n"]]]},
                  "ic": a(b.get("ic"), 3), "ecart": a(sum(ecarts) / len(ecarts), 3), "depuis": per[0]["j"].isoformat(),
                  "ans": [[a_, sum(x["v"] == "oui" for x in g), sum(x["n"] != 0 for x in g)] for a_ in sorted({p["j"].year for p in per}) for g in [[x for p in per if p["j"].year == a_ for x in p["l"]]]]}
    return {"le": dt.date.today().isoformat(), "mesures": [m[0] for m in MESURES.values() if m[3]], "h": res,
            "seules": [{"id": mid, "nom": MESURES[mid][0], "h": {h: solidite(x) for h, x in l.items() if len(x) >= 16}} for mid, l in seules.items()]}


def solidite(x):
    """Une mesure seule, x : [(corrélation de rang avec le mouvement qui suit, devises bien orientées, devises orientées)].
    pct : part dans le bon sens ; ic, a, b : corrélation moyenne sur tout le passé, puis sur chaque moitié.
    « tient » vaut 1 ou −1 si l'effet dépasse 2,5 erreurs types et garde son signe dans les deux moitiés, 0 sinon."""
    moy = lambda v: sum(v) / len(v)  # noqa: E731
    ok, tot = sum(y[1] for y in x), sum(y[2] for y in x)
    x = [y[0] for y in x]
    m, k = moy(x), len(x) // 2
    e = math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1) / len(x)) or 1e-9
    a, b = moy(x[:k]), moy(x[k:])
    return {"pct": round(100 * ok / tot, 1) if tot else None, "ic": round(m, 3), "t": round(m / e, 1), "a": round(a, 3), "b": round(b, 3), "n": len(x), "tient": (1 if m > 0 else -1) if abs(m / e) >= 2.5 and a * b > 0 else 0}


def rejouer(brut, cours, n=300):
    """Les scores des mesures seules, recalculés pour les n derniers fixings avec les données déjà publiées à chaque date.
    La page s'en sert pour montrer un biais dans le temps avant que le bot ait sa propre mémoire."""
    s, jours = Series(brut, passe=True), sorted(cours)[-n:]
    res = {"le": dt.date.today().isoformat(), "devises": DEVISES, "dates": [], "s": {h: [] for h in HZ}}
    for j in jours:
        res["dates"].append(j.isoformat())
        for h in HZ:
            m = calculer_une(s, j, h)
            res["s"][h].append([round(m[d]) for d in DEVISES] if m else None)
    return res


def ecarts_types(s, t, h):
    """{mesure: {devise: écart type}} le jour t, pour les mesures dont l'historique existe."""
    r = {mid: une(mid, h, t, s, None)[0] for mid, m in MESURES.items() if h in m[2] and m[3]}
    return {mid: z for mid, z in r.items() if len(z) >= 4}


def calculer_une(s, t, h, zs=None):
    total, brut, n = 0, {d: 0.0 for d in DEVISES}, 0
    for mid, z in (ecarts_types(s, t, h) if zs is None else zs).items():
        p = MESURES[mid][2][h]
        total, n = total + p ** 2, n + 1
        for d, v in z.items():
            brut[d] += v * p
    if n < 2:
        return None
    m = sum(brut.values()) / 8
    return {d: borner((v - m) * echelle(h, total, True), PLAFOND) for d, v in brut.items()}


def externes():
    """Ce qui n'est pas une série : pricing des réunions, juste valeur de valeur.py, prévisions annuelles."""
    ind = lire_json(os.path.join("donnees", "indicateurs.json"), {}) or {}
    v = lire_json(os.path.join("donnees", "valeur.json"), {}) or {}
    if not v.get("date") or (dt.date.today() - dt.date.fromisoformat(v["date"])).days > 7:
        v = {}
    return {"pricing": ind.get("pricing") or {}, "valeur": [l for l in v.get("lignes", []) if l.get("statut", "ok") == "ok" and l.get("r2") is not None and l.get("z") is not None],
            "an": {c: x["v"] for c, x in (ind.get("indicateurs") or {}).items() if c.startswith(("pib_", "ppa_"))}}


def relever(brut):
    """Prolonge le VIX et le pétrole avec le dernier cours relevé au passage (page.py releve) : les séries officielles ont un à six
    jours de retard, trop pour une échéance d'un jour. Le Brent suit la variation du WTI. Une donnée officielle du même jour l'emporte."""
    for cle, x in (lire_json(os.path.join("donnees", "releves.json"), {}) or {}).items():
        j, s = dt.date.fromisoformat(x["date"]), brut.get(cle) or {}
        if not s or max(s) >= j or (dt.date.today() - j).days > 1:
            continue
        if cle == "wti" and brut.get("brent"):
            b = max(brut["brent"])
            avant = [d for d in s if d <= b]
            if avant and b < j:
                brut["brent"][j] = brut["brent"][b] * x["v"] / s[max(avant)]
        s[j] = x["v"]
    return brut


def du_passage(hz=HZ):
    """Mesures du jour, avec la juste valeur si valeur.py est passé. Lues par page.py."""
    j = lire_json(os.path.join("donnees", "series.json"), None)
    brut = {c: {dt.date.fromordinal(o): v for o, v in l} for c, l in (j or {}).get("series", {}).items()}
    site = lire_json(os.path.join("site", "donnees.json"), {}) or {}
    for c, x in reconstituer(site).items():
        brut.setdefault(c, x)
    ext = externes()
    if not ext["pricing"]:
        ext["pricing"] = site.get("pricing") or {}
    if not ext["an"]:
        ext["an"] = {c: x["v"] for c, x in (site.get("series") or {}).items() if c.startswith(("pib_", "ppa_"))}
    return calculer(Series(relever(brut)), dt.date.today(), ext, hz=hz)


def garder(brut):
    """donnees/series.json : quatre ans de chaque série utile, pour les étapes suivantes du même passage."""
    utiles = {f for m in MESURES.values() for f in m[1]}
    lim = dt.date.today() - dt.timedelta(days=1500)
    ecrire_json(os.path.join("donnees", "series.json"), {"series": {c: [[d.toordinal(), v] for d, v in sorted(x.items()) if d >= lim and v is not None]
                                                                   for c, x in brut.items() if c in utiles or c.rsplit("_", 1)[0] in utiles}})


if __name__ == "__main__":
    for h, x in du_passage().items():
        print(f"\n{h}")
        for d in sorted(x, key=lambda d: -x[d]["pts"]):
            print(f"  {d} {x[d]['pts']:+6.1f}  " + " · ".join(f"{MESURES[a][0]} {c:+.0f} ({b})" for a, b, c, _ in x[d]["l"] if abs(c) >= 1))
