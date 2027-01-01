#!/usr/bin/env python3
"""La page scalping (site/scalping.html) : ce qui pousse chaque devise à 1, 2 et 3 jours, écrit dans site/scalping.json.

    python scripts/scalp.py quel            # quelle consigne suivre à cette heure
    python scripts/scalp.py etat [heures]   # directions en place, événements comptés, rendez-vous, titres récents
    python scripts/scalp.py verifier        # contrôle sortie/scalp.json
    python scripts/scalp.py publier         # calcule et écrit

Trois étages, tous limités aux trois derniers jours de marché :
- les moteurs du jour (taux américain à 10 ans, Bourse, pétrole) : un relevé par séance, remplacé à chaque passage, noté par le code. Ils ne comptent
  que pour leur propre séance : sur 2012-2022 ils expliquent la devise le jour même (60 à 84 % des jours), et plus rien le lendemain (48 à 53 %) ;
- les événements (données, banques centrales, politique, Chine, interventions), avec leur effet de -3 à 3 sur chaque devise ;
- l'usure des événements : moitié du poids toutes les 12 heures à 1 jour, 24 à 2 jours, 36 à 3 jours, et moitié encore par jour au-delà de la durée.
Dans un même canal et un même sens, le deuxième fait compte pour moitié, le troisième pour un quart : une histoire répétée ne fait pas un biais.
La page refait le même calcul en continu. Chaque passage est noté avec les cours (site/resultats.json), puis jugé à la fin de la séance."""
import contextlib, datetime as dt, hashlib, io, itertools, json, math, os, re, sys, urllib.request
from zoneinfo import ZoneInfo

import page
from commun import DEVISES, ecrire_json, lire_json

HZ = ["1j", "2j", "3j"]
SITE, SORTIE = os.path.join("site", "scalping.json"), os.path.join("sortie", "scalp.json")
RESULTATS, RELAIS = os.path.join("site", "resultats.json"), "https://biais-fx.elie08am.workers.dev/api/cours"
CANAUX = ["donnée", "banque centrale", "taux", "risque", "pétrole", "Chine", "intervention", "politique", "flux"]
# moteur : nom, unité, seuils (net, fort), canal, effet sur chaque devise à chaque seuil quand il monte. Devises retenues : celles qui suivent le moteur
# au moins 59 % des jours (etudes/moteurs_2012_2022.py) ; USD et GBP face à la Bourse, EUR face au pétrole sont sous 56 % et ne comptent pas.
MOTEURS = {"taux": ("Taux américain à 10 ans", "pb", (3, 7), "taux", {"USD": (1, 2), "JPY": (-1, -2)}),
           "bourse": ("S&P 500", "%", (.5, 1.2), "risque", {"AUD": (1, 2), "NZD": (1, 2), "CAD": (1, 1), "CHF": (-1, -1), "JPY": (-1, -2)}),
           "petrole": ("WTI", "%", (1.5, 4), "pétrole", {"CAD": (1, 2), "JPY": (-1, -1)})}
NY, FERIES = ZoneInfo("America/New_York"), {(12, 25), (1, 1)}
LONGUEURS = {"moment": 190, "fait": 150, "1j": 210, "2j": 170, "3j": 170, "veille": 190, "bascule": 130}
VIE = 72                      # heures de marché
PALIERS = (.1, 1, 2)          # partagé, léger, net, fort
PARIS = page.MOMENT.tzinfo or dt.timezone(dt.timedelta(hours=1))
txt = page.txt


def moment(q):
    """Date seule : midi, faute de mieux. L'heure manquante reste manquante à l'affichage."""
    q = txt(q)
    try:
        d = dt.datetime.fromisoformat((q + "T12:00" if len(q) == 10 else q).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=PARIS)
    except ValueError:
        return None


def maintenant():
    return page.MOMENT if page.MOMENT.tzinfo else page.MOMENT.replace(tzinfo=PARIS)


def cloture(j):
    """Fin de la séance du jour j : 17 h à New York."""
    return dt.datetime.combine(j, dt.time(17), NY)


def chome(j):
    return j.weekday() >= 5 or (j.month, j.day) in FERIES


def age(q, m):
    """Heures de marché entre q et m : week-ends, 25 décembre et 1er janvier ne comptent pas."""
    h, j = (m - q).total_seconds(), q.astimezone(NY).date()
    while cloture(j - dt.timedelta(days=1)) < m:
        if chome(j):
            h -= max(0, (min(m, cloture(j)) - max(q, cloture(j - dt.timedelta(days=1)))).total_seconds())
        j += dt.timedelta(days=1)
    return max(0, h / 3600)


def ouvert(m):
    j = m.astimezone(NY)
    return not chome((j + dt.timedelta(days=1)).date() if j.hour >= 17 else j.date())


def seance(k, m):
    """Fin de la k-ième séance à venir. À moins de trois heures de la clôture, « 1 jour » veut dire la séance suivante."""
    j, n = m.astimezone(NY).date(), 0
    while True:
        if not chome(j) and (cloture(j) - m).total_seconds() >= 3 * 3600:
            n += 1
            if n == k:
                return cloture(j)
        j += dt.timedelta(days=1)


def soldes(evs, d, m):
    """Solde de chaque échéance pour une devise. Même canal, même sens : poids entier, puis moitié, puis quart."""
    r, visee = {}, seance(1, m)
    for k, h in enumerate(HZ, 1):
        c = {}
        for e in evs:
            p, q = e["effets"].get(d), moment(e["t"])
            if len(e["t"]) == 10:
                q = min(q, m)
            if not p or q > m + dt.timedelta(minutes=5):
                continue
            if e.get("moteur"):
                if k == 1 and cloture(seance_de(q)) == visee:
                    c.setdefault((e["canal"], p > 0), []).append(p)
            else:
                c.setdefault((e["canal"], p > 0), []).append(p * .5 ** (age(q, m) / (12 * k) + max(0, k - e["duree"])))
        r[h] = round(sum(x * .5 ** i for l in c.values() for i, x in enumerate(sorted(l, key=lambda x: -abs(x)))), 2)
    return r


def evenement_moteur(cle, x, ecrit):
    """Relevé d'un moteur, transformé en événement par les seuils : le jugement n'a pas son mot à dire."""
    nom, unite, seuils, canal, effets = MOTEURS[cle]
    v, q = float(x["var"]), moment(x["heure"])
    n = sum(abs(v) >= b for b in seuils)
    f = {d: (1 if v > 0 else -1) * p[n - 1] for d, p in effets.items() if p[n - 1]} if n else {}
    return {"id": f"m-{cle}-{seance_de(q):%m%d}", "t": txt(x["heure"]), "canal": canal, "duree": 1, "effets": f, "moteur": cle, "var": v, "valeur": txt(x["valeur"]),
            "fait": f"{nom} : {txt(x['valeur'])}, {v:+.1f} {unite} sur la séance".replace(".", ","), "source": txt(x["source"]), "lien": txt(x["lien"]), "ecrit": ecrit}


def seance_de(q):
    j = q.astimezone(NY)
    return (j + dt.timedelta(days=1)).date() if j.hour >= 17 else j.date()


def mots(s):
    n = sum(abs(s) >= p for p in PALIERS)
    return "partagé" if not n else ("haussier" if s > 0 else "baissier") + ("", " léger", " net", " fort")[n]


def cases():
    return (lire_json(page.GRILLE, {}) or {}).get("cases") or {}


def dernier_complet(vc):
    """Heure à laquelle la grille a refait ses cases à 1 jour."""
    l = [m for d in DEVISES for m in [moment((vc.get(d) or {}).get("1j", {}).get("revu"))] if m]
    return max(l) if l else dt.datetime.min.replace(tzinfo=dt.timezone.utc)


def vivants(evs, m):
    return [e for e in evs or [] if (e.get("effets") or e.get("moteur")) and moment(e["t"]) and age(moment(e["t"]), m) < VIE]


def controler(pub, vieux):
    err, m = [], maintenant()
    for i, e in enumerate(pub.get("evenements") or [], 1):
        n = f"événement {i}"
        for k in ("fait", "source"):
            if not txt(e.get(k)):
                err.append(f"{n} : « {k} » vide")
        if len(txt(e.get("fait"))) > LONGUEURS["fait"]:
            err.append(f"{n} : fait trop long ({len(txt(e['fait']))} caractères, {LONGUEURS['fait']} au plus)")
        if e.get("canal") not in CANAUX:
            err.append(f"{n} : canal parmi {', '.join(CANAUX)}")
        if e.get("duree") not in (1, 2, 3):
            err.append(f"{n} : duree 1, 2 ou 3 (jours pendant lesquels l'événement compte)")
        f = e.get("effets")
        if not isinstance(f, dict) or not f or any(d not in DEVISES or p not in (-3, -2, -1, 1, 2, 3) for d, p in f.items()):
            err.append(f"{n} : effets par devise, de -3 à 3 sans zéro, par exemple {{\"USD\": 2, \"AUD\": -1}}")
        if not txt(e.get("lien")).startswith("https://"):
            err.append(f"{n} : lien https obligatoire")
        q = moment(e.get("heure"))
        if not q:
            err.append(f"{n} : heure au format 2026-12-28T15:30, ou 2026-12-28 si l'heure n'est pas connue")
        elif q.date() > m.date() or (len(txt(e["heure"])) > 10 and q > m + dt.timedelta(minutes=5)) or age(q, m) >= VIE:
            err.append(f"{n} : {e['heure']} est dans le futur ou date de plus de trois jours de marché")
    for k, x in (pub.get("moteurs") or {}).items():
        if k not in MOTEURS or not isinstance(x, dict):
            err.append(f"moteurs : « {k} » inconnu, attendu {', '.join(MOTEURS)}")
        elif not txt(x.get("absent")):
            q = moment(x.get("heure"))
            if not isinstance(x.get("var"), (int, float)) or abs(x["var"]) > (60 if k == "taux" else 25):
                err.append(f"moteur {k} : var en {MOTEURS[k][1]}, variation depuis la clôture précédente, par exemple 4.5 ou -1.2")
            if not txt(x.get("valeur")) or not txt(x.get("source")) or not txt(x.get("lien")).startswith("https://"):
                err.append(f"moteur {k} : valeur, source et lien https obligatoires, ou {{\"absent\": \"raison\"}}")
            if not q or len(txt(x["heure"])) < 16 or q > m + dt.timedelta(minutes=5) or age(q, m) > 20:
                err.append(f"moteur {k} : heure de la cotation au format 2026-12-28T15:30, moins de 20 heures de marché")
    for i, e in enumerate(pub.get("rendez_vous") or [], 1):
        q = moment(e.get("quand"))
        if e.get("devise") not in DEVISES or not txt(e.get("titre")) or not q or len(txt(e.get("quand"))) < 16 or not m < q < m + dt.timedelta(days=4):
            err.append(f"rendez-vous {i} : devise, titre et quand (2026-12-29T16:00, dans les quatre jours) obligatoires")
    for d, t in (pub.get("textes") or {}).items():
        if d not in DEVISES or not isinstance(t, dict):
            err.append(f"textes : « {d} » inconnu")
            continue
        for k, x in t.items():
            if k not in LONGUEURS or k in ("moment", "fait") or not txt(x) or len(txt(x)) > LONGUEURS.get(k, 0):
                err.append(f"textes {d} {k} : champ inconnu, vide ou plus de {LONGUEURS.get(k, 0)} caractères ({len(txt(x))})")
    if len(txt(pub.get("moment"))) > LONGUEURS["moment"]:
        err.append(f"moment : {LONGUEURS['moment']} caractères au plus")
    connus = {e["id"] for e in vieux.get("evenements") or []} | {secours_id(d, f) for d, _, f in candidats(cases(), [], m)} | {f"{e['dev']} {e['t']}" for e in vieux.get("ev") or [] if e.get("ajout")}
    err += [f"retirer : « {x} » inconnu" for x in pub.get("retirer") or [] if x not in connus]
    return err


def rendez_vous(vieux, pub=None):
    """Annonces des quatre prochains jours, importance moyenne ou forte, plus celles de la grille et celles ajoutées à la main (le flux en oublie)."""
    m, l = maintenant(), {}
    fin = m + dt.timedelta(days=4)
    for e in lire_json(os.path.join("donnees", "calendrier.json"), []) or []:
        q = moment(txt(e.get("quand")).replace(" ", "T"))
        if q and m - dt.timedelta(hours=12) <= q <= fin:
            l[(q, e["devise"], txt(e["titre"]))] = {"t": q.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "dev": e["devise"], "titre": txt(e["titre"]), "fort": e.get("importance") == "forte",
                                                    "prevu": txt(e.get("consensus")), "prec": txt(e.get("precedent"))}
    if not l:
        l = {(moment(e["t"]), e["dev"], e["titre"]): e for e in vieux.get("ev") or [] if not e.get("ajout") and moment(e["t"]) and moment(e["t"]) >= m - dt.timedelta(hours=12)}
    pris = {(q, d) for q, d, _ in l}
    for e in (lire_json(page.GRILLE, {}) or {}).get("agenda") or []:
        q = moment(e.get("quand"))
        if q and m - dt.timedelta(hours=12) <= q <= fin and (q, e.get("devise")) not in pris:
            l[(q, e["devise"], txt(e["evenement"]))] = {"t": q.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "dev": e["devise"], "titre": txt(e["evenement"]), "fort": True, "prevu": txt(e.get("attendu")), "prec": ""}
    ajouts = [e for e in vieux.get("ev") or [] if e.get("ajout") and f"{e['dev']} {e['t']}" not in ((pub or {}).get("retirer") or [])] + [{"t": txt(e["quand"]), "dev": e["devise"], "titre": txt(e["titre"]), "fort": bool(e.get("fort")), "prevu": txt(e.get("prevu")), "prec": txt(e.get("prec")), "ajout": 1} for e in (pub or {}).get("rendez_vous") or []]
    for e in ajouts:
        q = moment(e["t"])
        if m - dt.timedelta(hours=12) <= q <= fin and not any(d == e["dev"] and abs((x - q).total_seconds()) < 60 and (not v.get("ajout") or t == e["titre"]) for (x, d, t), v in l.items()):
            l[(q, e["dev"], e["titre"])] = {**e, "t": q.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")}
    return [l[k] for k in sorted(l, key=lambda k: (k[0], k[1]))]


def secours_id(d, f):
    return hashlib.sha1((d + txt(f.get("fait"))).encode()).hexdigest()[:6]


def candidats(vc, evs, m, ecartes=()):
    """Faits récents de la grille (hors mesures) qui ne sont pas encore dans le registre."""
    pris, l = {e["lien"] for e in evs}, []
    for d in DEVISES:
        c = (vc.get(d) or {}).get("1j") or {}
        for s, signe in (("pour", 1), ("contre", -1)):
            for f in c.get(s) or []:
                p, q = {"fort": 3, "moyen": 2, "faible": 1}.get(txt(f.get("poids")).lower()), moment(f.get("date"))
                if p and q and not f.get("mesure") and f.get("lien") not in pris and secours_id(d, f) not in ecartes and age(q, m) < VIE:
                    l.append((d, signe * p, f))
    return l


def relever_prix():
    """Cours du moment, par le relais du site. Sans réponse, le passage est publié sans cours : il ne sera pas jugé."""
    try:
        with urllib.request.urlopen(urllib.request.Request(RELAIS, headers={"User-Agent": "biais-fx"}), timeout=15) as x:
            usd = json.load(x)["usd"]
        c = lire_json(os.path.join("site", "cours.json"), {}) or {}
        ok = all(usd.get(d) and (not (c.get("usd") or {}).get(d) or abs(math.log(usd[d] / c["usd"][d][-1])) < .06) for d in DEVISES if d != "USD")
        return {d: round(usd[d], 8) for d in DEVISES if d != "USD"} if ok else None
    except Exception as e:
        print(f"cours du relais indisponibles ({type(e).__name__}) : ce passage ne sera pas jugé")
        return None


def face_panier(a, b):
    """Mouvement de chaque devise face à la moyenne des huit, en %, entre deux relevés."""
    v = {d: 100 * math.log(b.get(d, 1) / a.get(d, 1)) for d in DEVISES}
    moy = sum(v.values()) / len(v)
    return {d: round(x - moy, 3) for d, x in v.items()}


ORDRE = ["EUR", "GBP", "AUD", "NZD", "USD", "CAD", "CHF", "JPY"]


def watchlist(s, evs, m):
    """Les oppositions les plus nettes, une par histoire : même règle que le bouton de la page."""
    c = lire_json(os.path.join("site", "cours.json"), {}) or {}
    n, val = len(c.get("dates") or []), lambda d, i: 1 if d == "USD" else c["usd"][d][i]
    visee = seance(1, m)
    part = {d: [e["effets"].get(d, 0) * ((cloture(seance_de(moment(e["t"]))) == visee) if e.get("moteur") else .5 ** (age(min(moment(e["t"]), m), m) / 12)) for e in evs] for d in DEVISES}

    def cos(x, y):
        q = lambda a, b: sum(u * v for u, v in zip(a, b))
        z = math.sqrt(q(x, x) * q(y, y))
        return q(x, y) / z if z else 0
    tout, pris = [], []
    for a, b in itertools.combinations(ORDRE, 2):
        e = s[a] - s[b]
        if abs(e) >= 1.5 and min(abs(s[a]), abs(s[b])) >= PALIERS[0]:
            v = 1 if e > 0 else -1
            f, g = (a, b) if v > 0 else (b, a)
            tout.append((round(abs(e), 1), a, b, v, f, g, [x - y for x, y in zip(part[f], part[g])],
                         [v * math.log(val(a, k) / val(b, k) * val(b, k - 1) / val(a, k - 1)) for k in range(max(1, n - 60), n)]))
    for z in sorted(tout, key=lambda z: -z[0]):
        if len(pris) < 3 and not any(z[4] == y[4] or z[5] == y[5] or cos(z[6], y[6]) > .8 or cos(z[7], y[7]) > .5 for y in pris):
            pris.append(z)
    return [[z[1] + z[2], z[3], z[0]] for z in pris]


def juger(r):
    """Chaque passage contre le mouvement réel, de son relevé de cours à la fin de la séance visée. Un biais du matin par séance fait le résultat ;
    « figé » est le premier biais de la semaine laissé tel quel : si l'on ne fait pas mieux, les mises à jour n'apportent rien."""
    prix = [(moment(t), p) for t, p in r["cours"]]

    def sortie(fin):
        l = [(abs((t - fin).total_seconds()), p) for t, p in prix if dt.timedelta(hours=-2.5) <= t - fin <= dt.timedelta(hours=60) and age(min(t, fin), max(t, fin)) <= 10]
        return min(l, key=lambda x: x[0])[1] if l else None
    vide = lambda: {"n": 0, "bons": 0, "moy": 0., "seances": 0}
    g = {k: vide() for k in ("matin", "tous", "fige", "2j", "3j", "w")}

    def noter(nom, s, v):
        g[nom]["n"] += 1
        g[nom]["bons"] += s * v > 0
        g[nom]["moy"] += v if s > 0 else -v
    jours, listes, semaine, vues = [], [], {}, {k: set() for k in g}
    for e in r["passages"]:
        m = moment(e["le"])
        sem = seance(1, m).isocalendar()[:2]
        semaine.setdefault(sem, e["s"]["1j"])
        a = next((p for t, p in prix if abs((t - m).total_seconds()) < 900), None)
        for k, h in enumerate(HZ, 1):
            fin = seance(k, m)
            b = sortie(fin) if a else None
            if k == 1:
                for x in e.get("w") or []:
                    listes.append({"le": e["le"], "p": x[0], "sens": x[1], "e": x[2], "r": round(x[1] * 100 * (b.get(x[0][:3], 1) / b.get(x[0][3:], 1) / (a.get(x[0][:3], 1) / a.get(x[0][3:], 1)) - 1), 2) if b else None})
                    if b:
                        noter("w", 1, listes[-1]["r"])
                        vues["w"].add(fin)
            if not b:
                continue
            v = face_panier(a, b)
            matin = k == 1 and 6 <= m.astimezone(PARIS).hour < 12 and fin not in vues["matin"]
            for nom, s in [("tous" if k == 1 else h, e["s"][h])] + ([("matin", e["s"]["1j"]), ("fige", semaine[sem])] if matin else []):
                vues[nom].add(fin)
                for d, x in zip(DEVISES, s):
                    if abs(x) >= PALIERS[0]:
                        noter(nom, x, v[d])
            if matin:
                jours.append({"jour": f"{fin:%Y-%m-%d}", "le": e["le"], "s": e["s"]["1j"], "v": [v[d] for d in DEVISES]})
    for k, x in g.items():
        x["moy"], x["seances"] = round(x["moy"] / x["n"], 3) if x["n"] else 0, len(vues[k])
    return {"depuis": r["passages"][0]["le"] if r["passages"] else None, **g}, jours, listes


def composer(pub, vieux):
    vc, m = cases(), maintenant()
    ecrit, retirer = m.isoformat(timespec="minutes"), set(pub.get("retirer") or [])
    evs = [e for e in vivants(vieux.get("evenements"), m) if e["id"] not in retirer and not e.get("grille")]
    for e in pub.get("evenements") or []:
        x = {"id": hashlib.sha1(txt(e["fait"]).lower().encode()).hexdigest()[:6], "t": txt(e["heure"]), "canal": e["canal"], "duree": e["duree"], "effets": e["effets"],
             **{k: txt(e.get(k)) for k in ("fait", "source", "lien")}, "ecrit": ecrit}
        evs = [a for a in evs if a["id"] != x["id"]] + [x]
    for k, x in (pub.get("moteurs") or {}).items():
        if not txt(x.get("absent")):
            e = evenement_moteur(k, x, ecrit)
            evs = [a for a in evs if a["id"] != e["id"]] + [e]
    # devise sans aucun événement au registre : les faits récents de la grille servent de secours
    vides = {d for d in DEVISES if not any(d in e["effets"] for e in evs)}
    ecartes = ((vieux.get("ecartes") or []) + [x for x in pub.get("retirer") or [] if re.fullmatch(r"[0-9a-f]{6}", x)])[-200:]
    for d, p, f in candidats(vc, evs, m, ecartes):
        if d in vides:
            evs.append({"id": secours_id(d, f), "t": f["date"], "canal": "donnée", "duree": 1, "effets": {d: p}, "fait": txt(f["fait"]), "source": txt(f["source"]), "lien": f["lien"], "ecrit": ecrit, "grille": 1})
    evs.sort(key=lambda e: moment(e["t"]), reverse=True)
    res = {}
    for d in DEVISES:
        a, n = (vieux.get("devises") or {}).get(d) or {}, (pub.get("textes") or {}).get(d) or {}
        s = soldes(evs, d, m)
        frais = (q := moment(a.get("le"))) and age(q, m) < 30
        t = {k: txt(n.get(k)) or (a.get("textes") or {}).get(k, "") if frais or n else "" for k in ("1j", "2j", "3j", "veille", "bascule")}
        res[d] = {"s": s, "textes": t, "le": ecrit if n else a.get("le") if frais else None}
    mom = txt(pub.get("moment")) or (vieux.get("moment") if (q := moment(vieux.get("moment_le"))) and age(q, m) < 14 else "") or ""
    return {"maj": ecrit, "moment": mom, "moment_le": ecrit if txt(pub.get("moment")) else vieux.get("moment_le"), "ordre": DEVISES, "devises": res, "evenements": evs, "ev": rendez_vous(vieux, pub),
            "ecartes": ecartes, "absents": {k: txt(x.get("absent")) for k, x in (pub.get("moteurs") or {}).items() if txt(x.get("absent"))}, "bilan": vieux.get("bilan")}


def montrer(r):
    print("| devise | " + " | ".join(HZ) + " |\n" + "|---" * 4 + "|")
    for d in sorted(DEVISES, key=lambda d: -r["devises"][d]["s"]["1j"]):
        print(f"| {d} | " + " | ".join(f"{mots(r['devises'][d]['s'][h])} ({r['devises'][d]['s'][h]:+.1f})" for h in HZ) + " |")


def lire_sortie():
    p = page.chemin(SORTIE)
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def quel(m, complet):
    """Consigne du moment. En journée, un passage court, sauf si la grille n'a pas été refaite aujourd'hui (passage du matin manqué)."""
    if not ouvert(m) and (8 <= m.hour < 21 or (m.month, m.day) in FERIES):
        return "aucune : marché fermé, arrête-toi sans rien écrire"
    if not 8 <= m.hour < 21:
        return "CONSIGNE_COMPLETE.md"
    return "CONSIGNE_COURTE.md" if complet.astimezone(m.tzinfo).date() == m.date() else "CONSIGNE_COMPLETE.md"


def cmd_quel():
    print(quel(maintenant(), dernier_complet(cases())))


def cmd_etat():
    import donnees, sources
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            donnees.cmd_calendrier()
    except SystemExit:
        print("calendrier indisponible : les rendez-vous déjà connus restent affichés")
    vieux, m = lire_json(SITE, {}) or {}, maintenant()
    r = composer({}, vieux)
    print(f"{m:%d/%m/%Y %H:%M}, dernier passage scalping : {txt(vieux.get('maj'))[:16] or 'jamais'}\n")
    montrer(r)
    res = lire_json(RESULTATS, {}) or {}
    p = relever_prix() if ouvert(m) else None
    if p and res.get("cours"):
        debut = cloture(seance_de(m) - dt.timedelta(days=1))
        d0 = next((x for x in res["cours"] if moment(x[0]) >= debut - dt.timedelta(hours=2)), res["cours"][-1])
        for nom, x in (("le dernier passage", res["cours"][-1]), ("le début de séance", d0)):
            print(f"\nMouvement réel face au panier depuis {nom} ({x[0][5:16]}) : " + ", ".join(f"{d} {v:+.2f} %" for d, v in sorted(face_panier(x[1], p).items(), key=lambda z: -z[1])))
    print("\nMoteurs du jour à relever : " + ", ".join(f"{k} ({MOTEURS[k][0]}, var en {MOTEURS[k][1]}, seuils {MOTEURS[k][2][0]} et {MOTEURS[k][2][1]})".replace(".", ",") for k in MOTEURS))
    print("\nÉvénements comptés :" + ("" if r["evenements"] else " aucun"))
    for e in r["evenements"]:
        print(f"- {e['id']} {e['t'][:16]} {e['canal']}, {e['duree']} j, " + " ".join(f"{d}{p:+d}" for d, p in e["effets"].items()) + f" : {e['fait']}" + (" [secours, à reprendre]" if e.get("grille") else ""))
    c = candidats(cases(), [e for e in r["evenements"] if not e.get("grille")], m, r["ecartes"])
    if c:
        print("\nFaits de la grille absents du registre, à reprendre s'ils jouent encore à 1, 2 ou 3 jours :")
        for d, p, f in c:
            print(f"- {secours_id(d, f)} {d}{p:+d} {f['date']} {f['fait']} ({f['source']}, {f['lien']})")
    print("\nRendez-vous des 72 prochaines heures (UTC) :")
    for e in r["ev"]:
        if m <= moment(e["t"]) <= m + dt.timedelta(hours=72):
            print(f"- {e['t']} {e['dev']} {'FORT ' if e['fort'] else ''}{e['titre']} (attendu {e['prevu'] or '—'}, précédent {e['prec'] or '—'})" + (f" [ajouté à la main, à retirer avec « {e['dev']} {e['t']} » s'il est faux]" if e.get("ajout") else ""))
    h = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    print(f"\nTitres des {h} dernières heures :")
    sources.cmd_fil(h)


def cmd_verifier():
    pub, vieux = lire_sortie(), lire_json(SITE, {}) or {}
    err = controler(pub, vieux)
    print("\n".join(err) if err else f"{len(pub.get('evenements') or [])} événement(s) valides")
    if not err:
        r = composer(pub, vieux)
        montrer(r)
        for d in DEVISES:
            manque = [k for k in ("1j", "2j", "3j", "veille", "bascule") if not r["devises"][d]["textes"][k]]
            if manque:
                print(f"à revoir, {d} : texte manquant pour {', '.join(manque)}")
        if ouvert(maintenant()) and set(MOTEURS) - set(pub.get("moteurs") or {}):
            print("à revoir : moteurs non relevés : " + ", ".join(sorted(set(MOTEURS) - set(pub.get("moteurs") or {}))))
        for e in pub.get("evenements") or []:
            if e["canal"] in ("risque", "pétrole", "flux", "taux") and re.search(r"(?i)clôtur|réglé|\bS&P|nasdaq|nikkei|\bWTI\b|\bbrent\b|taux .{0,20}10 ans", e["fait"]):
                print(f"à revoir : « {e['fait'][:70]} » décrit un mouvement de marché, pas sa cause : c'est le rôle des moteurs")
    sys.exit(1 if err else 0)


def cmd_publier():
    pub, vieux = lire_sortie(), lire_json(SITE, {}) or {}
    err = controler(pub, vieux)
    if err:
        sys.exit("refusé :\n" + "\n".join(err))
    r, m = composer(pub, vieux), maintenant()
    res = lire_json(RESULTATS, None) or {"cours": [], "passages": []}
    if ouvert(m):
        p = relever_prix()
        if p:
            res["cours"] = res["cours"][-1999:] + [[r["maj"], p]]
        res["passages"] = res["passages"][-1499:] + [{"le": r["maj"], "s": {h: [r["devises"][d]["s"][h] for d in DEVISES] for h in HZ}, "w": watchlist({d: r["devises"][d]["s"]["1j"] for d in DEVISES}, r["evenements"], m)}]
    r["bilan"], jours, listes = juger(res)
    ecrire_json(RESULTATS, {**res, "jours": jours[-60:], "listes": listes[-120:]})
    ecrire_json(SITE, r)
    if pub:
        os.replace(page.chemin(SORTIE), page.chemin(SORTIE + ".fait"))
    montrer(r)
    b = r["bilan"]
    dire = lambda x: f"{x['bons']}/{x['n']}" + (f" ({x['moy']:+.2f} % en moyenne)" if x["n"] else "")
    print(f"scalping : {len(r['evenements'])} événement(s), {len(r['ev'])} rendez-vous. Résultats sur {b['matin']['seances']} séance(s) : matin {dire(b['matin'])}, premier biais de la semaine laissé tel quel {dire(b['fige'])}, watchlist {dire(b['w'])}")


if __name__ == "__main__":
    cmds = {"quel": cmd_quel, "etat": cmd_etat, "verifier": cmd_verifier, "publier": cmd_publier}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        sys.exit("usage : python scripts/scalp.py [quel|etat [heures]|verifier|publier]")
    cmds[sys.argv[1]]()
