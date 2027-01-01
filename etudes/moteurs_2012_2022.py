"""Étude du 01/01/2027 : le mouvement d'un moteur (taux américain à 10 ans, VIX, pétrole) explique-t-il la devise le jour même, et prédit-il la séance suivante ?
Données : bougies 15 minutes, novembre 2012 à mars 2022 (github.com/ejtraderLabs/historical-data) ; taux du Trésor (github.com/epogrebnyak/ust) ; VIX et pétrole (github.com/datasets).
Usage : python etudes/moteurs_2012_2022.py <dossier des données>. Heure des fichiers = Paris + 1 h. N'est pas lancé par le bot."""
import glob, math, os, sys
import numpy as np, pandas as pd
R = sys.argv[1]
def paire(p):
    d = pd.read_csv(f"{R}/hd/{p}/{p}m15.csv"); d["t"] = pd.to_datetime(d[d.columns[0]]); d = d.drop_duplicates("t").set_index("t")["close"]
    return np.log(d.astype(float))
P = {p: paire(p) for p in ("EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF")}
def a(h):  # cours de chaque jour à l'heure du fichier h
    return pd.DataFrame({p: s[s.index.hour * 60 + s.index.minute <= h * 60 - 15].groupby(lambda t: t.normalize()).last() for p, s in P.items()}).dropna()
def devises(x):  # contre le dollar, puis face au panier des sept
    v = pd.DataFrame({"USD": 0 * x.EURUSD, "EUR": x.EURUSD, "GBP": x.GBPUSD, "JPY": -x.USDJPY, "AUD": x.AUDUSD, "CAD": -x.USDCAD, "CHF": -x.USDCHF})
    return v.sub(v.mean(axis=1), axis=0) * 100
H9, H22, H19 = a(10), a(23), a(19)          # 9 h, 22 h et 18 h à Paris
memejour = devises((H22 - H22.shift(1)).dropna())
seance = devises((H19 - H9).dropna())       # 9 h à 18 h
u = pd.read_csv(f"{R}/ust/ust/ust.csv"); u["d"] = pd.to_datetime(u[u.columns[0]]); dix = (u.set_index("d")["BC_10YEAR"].astype(float).diff() * 100).dropna()
v = pd.read_csv(glob.glob(f"{R}/finance-vix/data/*.csv")[0]); v["d"] = pd.to_datetime(v[v.columns[0]]); vix = (np.log(v.set_index("d")["CLOSE"].astype(float)).diff() * 100).dropna()
o = pd.read_csv([f for f in glob.glob(f"{R}/oil-prices/data/*.csv") if "wti-daily" in f][0]); o["d"] = pd.to_datetime(o[o.columns[0]]); wti = pd.to_numeric(o.set_index("d")[o.columns[1]], errors="coerce"); wti = (np.log(wti.where(wti > 0)).diff() * 100).dropna()
def juge(nom, m, d, sens, seuil):
    j = memejour[d]; x = pd.concat([m.rename("m"), j.rename("j")], axis=1).dropna(); x = x[x.m.abs() >= seuil]
    s = seance[d].copy(); m2 = m.reindex(m.index.union(s.index)).ffill(limit=3).shift(1).reindex(s.index); y = pd.concat([m2.rename("m"), s.rename("s")], axis=1).dropna(); y = y[y.m.abs() >= seuil]
    f = lambda z, c: (np.sign(z.m) * sens * np.sign(z[c]) > 0).mean() * 100
    moit = [f(y[y.index < "2017-07-01"], "s"), f(y[y.index >= "2017-07-01"], "s")]; es = 50 / math.sqrt(max(1, len(y)))
    print(f"{nom:34s} {d}  même jour {f(x, 'j'):4.1f} % ({len(x):4d})   séance suivante {f(y, 's'):4.1f} % ± {2 * es:3.1f} ({len(y):4d}), {moit[0]:4.1f} puis {moit[1]:4.1f}, {(np.sign(y.m) * sens * y.s).mean():+.3f} %")
print("Part des jours où la devise va dans le sens du moteur, face au panier (50 % = hasard)")
for s in (3, 7):
    juge(f"10 ans américain, au moins {s} pb", dix, "USD", 1, s); juge(f"10 ans américain, au moins {s} pb", dix, "JPY", -1, s)
for s in (5, 12):
    juge(f"VIX, au moins {s} %", vix, "AUD", -1, s); juge(f"VIX, au moins {s} %", vix, "USD", 1, s); juge(f"VIX, au moins {s} %", vix, "JPY", 1, s); juge(f"VIX, au moins {s} %", vix, "CHF", 1, s); juge(f"VIX, au moins {s} %", vix, "GBP", -1, s); juge(f"VIX, au moins {s} %", vix, "CAD", -1, s)
for s in (1.5, 4):
    juge(f"WTI, au moins {s} %", wti, "CAD", 1, s); juge(f"WTI, au moins {s} %", wti, "EUR", -1, s); juge(f"WTI, au moins {s} %", wti, "JPY", -1, s)
