#!/usr/bin/env python3
"""La page scalping (site/scalping.html) : ce qui pousse chaque devise à 1, 2 et 3 jours, écrit dans site/scalping.json.

    python scripts/scalp.py quel            # quelle consigne suivre à cette heure
    python scripts/scalp.py etat [heures]   # directions en place, événements comptés, rendez-vous, titres récents
    python scripts/scalp.py verifier        # contrôle sortie/scalp.json
    python scripts/scalp.py publier         # calcule et écrit

Aucune mesure de fond ici (ni taux sur une semaine, ni VIX sur une semaine) : seulement des événements datés des trois derniers jours de
marché, avec leur effet sur chaque devise. Un événement perd la moitié de son poids toutes les 12 heures à 1 jour, 24 à 2 jours, 36 à 3 jours,
et la moitié encore par jour au-delà de sa durée.
La page refait le même calcul en continu : le biais s'use entre deux passages."""
import contextlib, datetime as dt, hashlib, io, json, math, os, sys

import page
from commun import DEVISES, ecrire_json, lire_json

HZ = ["1j", "2j", "3j"]
SITE, SORTIE = os.path.join("site", "scalping.json"), os.path.join("sortie", "scalp.json")
CANAUX = ["donnée", "banque centrale", "risque", "pétrole", "Chine", "intervention", "politique", "flux"]
LONGUEURS = {"moment": 190, "fait": 150, "1j": 210, "2j": 170, "3j": 170, "veille": 190, "bascule": 130}
VIE, PLAFOND = 72, 3          # heures de marché ; poids au plus par canal et par sens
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


def age(q, m):
    """Heures de marché entre q et m : le week-end (vendredi 22 h UTC, dimanche 22 h UTC) ne compte pas."""
    q, m = q.astimezone(dt.timezone.utc), m.astimezone(dt.timezone.utc)
    h = (m - q).total_seconds() / 3600
    v = (q - dt.timedelta(days=(q.weekday() - 4) % 7)).replace(hour=22, minute=0, second=0, microsecond=0)
    while v < m:
        a, b = max(q, v), min(m, v + dt.timedelta(hours=48))
        h -= max(0, (b - a).total_seconds() / 3600)
        v += dt.timedelta(days=7)
    return max(0, h)


def soldes(evs, d, m):
    """Solde de chaque échéance pour une devise."""
    r = {}
    for k, h in enumerate(HZ, 1):
        c = {}
        for e in evs:
            p, q = e["effets"].get(d), moment(e["t"])
            if len(e["t"]) == 10:
                q = min(q, m)
            if p and q <= m + dt.timedelta(minutes=5):
                cle = (e["canal"], p > 0)
                c[cle] = c.get(cle, 0) + p * .5 ** (age(q, m) / (12 * k) + max(0, k - e["duree"]))
        r[h] = round(sum(max(-PLAFOND, min(PLAFOND, x)) for x in c.values()), 2)
    return r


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
    return [e for e in evs or [] if e.get("effets") and moment(e["t"]) and age(moment(e["t"]), m) < VIE]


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
    connus = {e["id"] for e in vieux.get("evenements") or []} | {f"{e['dev']} {e['t']}" for e in vieux.get("ev") or [] if e.get("ajout")}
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


def candidats(vc, evs, m):
    """Faits récents de la grille (hors mesures) qui ne sont pas encore dans le registre."""
    pris, l = {e["lien"] for e in evs}, []
    for d in DEVISES:
        c = (vc.get(d) or {}).get("1j") or {}
        for s, signe in (("pour", 1), ("contre", -1)):
            for f in c.get(s) or []:
                p, q = {"fort": 3, "moyen": 2, "faible": 1}.get(txt(f.get("poids")).lower()), moment(f.get("date"))
                if p and q and not f.get("mesure") and f.get("lien") not in pris and age(q, m) < VIE:
                    l.append((d, signe * p, f))
    return l


def juger(mesure, cours):
    """Sens annoncé au premier passage du jour contre la devise face au panier, du premier fixing qui suit au 1er, 2e ou 3e d'après."""
    dates, usd, r = cours.get("dates") or [], cours.get("usd") or {}, {}
    val = lambda d, i: 1 if d == "USD" else (usd.get(d) or [None] * len(dates))[i]
    for k, h in enumerate(HZ, 1):
        n = bons = 0
        for e in mesure:
            q = moment(e["le"])
            i = next((i for i, x in enumerate(dates) if moment(x + "T14:15") > q), None)
            if i is None or i + k >= len(dates) or not all(val(d, j) for d in DEVISES for j in (i, i + k)):
                continue
            v = {d: math.log(val(d, i + k) / val(d, i)) for d in DEVISES}
            moy = sum(v.values()) / len(v)
            for d, s in zip(DEVISES, e[h]):
                if abs(s) >= PALIERS[0]:
                    n, bons = n + 1, bons + (s * (v[d] - moy) > 0)
        r[h] = {"n": n, "bons": bons}
    return r


def composer(pub, vieux):
    vc, m = cases(), maintenant()
    ecrit, retirer = m.isoformat(timespec="minutes"), set(pub.get("retirer") or [])
    evs = [e for e in vivants(vieux.get("evenements"), m) if e["id"] not in retirer and not e.get("grille")]
    for e in pub.get("evenements") or []:
        x = {"id": hashlib.sha1(txt(e["fait"]).lower().encode()).hexdigest()[:6], "t": txt(e["heure"]), "canal": e["canal"], "duree": e["duree"], "effets": e["effets"],
             **{k: txt(e.get(k)) for k in ("fait", "source", "lien")}, "ecrit": ecrit}
        evs = [a for a in evs if a["id"] != x["id"]] + [x]
    # devise sans aucun événement au registre : les faits récents de la grille servent de secours
    vides = {d for d in DEVISES if not any(d in e["effets"] for e in evs)}
    for d, p, f in candidats(vc, evs, m):
        if d in vides:
            evs.append({"id": hashlib.sha1((d + f["fait"]).encode()).hexdigest()[:6], "t": f["date"], "canal": "donnée", "duree": 1, "effets": {d: p}, "fait": txt(f["fait"]), "source": txt(f["source"]), "lien": f["lien"], "ecrit": ecrit, "grille": 1})
    evs.sort(key=lambda e: moment(e["t"]), reverse=True)
    res = {}
    for d in DEVISES:
        a, n = (vieux.get("devises") or {}).get(d) or {}, (pub.get("textes") or {}).get(d) or {}
        s = soldes(evs, d, m)
        frais = (q := moment(a.get("le"))) and age(q, m) < 30
        t = {k: txt(n.get(k)) or (a.get("textes") or {}).get(k, "") if frais or n else "" for k in ("1j", "2j", "3j", "veille", "bascule")}
        res[d] = {"s": s, "textes": t, "le": ecrit if n else a.get("le") if frais else None}
    mesure = vieux.get("mesure") or []
    if ouvert(m) and m.hour >= 6 and not any(e["le"][:10] == ecrit[:10] for e in mesure):
        mesure = mesure[-259:] + [{"le": ecrit, **{h: [res[d]["s"][h] for d in DEVISES] for h in HZ}}]
    mom = txt(pub.get("moment")) or (vieux.get("moment") if (q := moment(vieux.get("moment_le"))) and age(q, m) < 14 else "") or ""
    return {"maj": ecrit, "moment": mom, "moment_le": ecrit if txt(pub.get("moment")) else vieux.get("moment_le"), "ordre": DEVISES, "devises": res, "evenements": evs, "ev": rendez_vous(vieux, pub),
            "suivi": juger(mesure, lire_json(os.path.join("site", "cours.json"), {}) or {}), "mesure": mesure}


def ouvert(m):
    return age(m - dt.timedelta(minutes=1), m) > 0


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
    if not 8 <= m.hour < 21:
        return "CONSIGNE_COMPLETE.md"
    if m.weekday() >= 5:
        return "aucune : marché fermé, arrête-toi sans rien écrire"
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
    print("\nÉvénements comptés :" + ("" if r["evenements"] else " aucun"))
    for e in r["evenements"]:
        print(f"- {e['id']} {e['t'][:16]} {e['canal']}, {e['duree']} j, " + " ".join(f"{d}{p:+d}" for d, p in e["effets"].items()) + f" : {e['fait']}" + (" [secours, à reprendre]" if e.get("grille") else ""))
    c = candidats(cases(), [e for e in r["evenements"] if not e.get("grille")], m)
    if c:
        print("\nFaits de la grille absents du registre, à reprendre s'ils jouent encore à 1, 2 ou 3 jours :")
        for d, p, f in c:
            print(f"- {d}{p:+d} {f['date']} {f['fait']} ({f['source']}, {f['lien']})")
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
    sys.exit(1 if err else 0)


def cmd_publier():
    pub, vieux = lire_sortie(), lire_json(SITE, {}) or {}
    err = controler(pub, vieux)
    if err:
        sys.exit("refusé :\n" + "\n".join(err))
    r = composer(pub, vieux)
    ecrire_json(SITE, r)
    if pub:
        os.replace(page.chemin(SORTIE), page.chemin(SORTIE + ".fait"))
    montrer(r)
    print(f"scalping : {len(r['evenements'])} événement(s), {len(r['ev'])} rendez-vous, suivi " + ", ".join(f"{h} {x['bons']}/{x['n']}" for h, x in r["suivi"].items()))


if __name__ == "__main__":
    cmds = {"quel": cmd_quel, "etat": cmd_etat, "verifier": cmd_verifier, "publier": cmd_publier}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        sys.exit("usage : python scripts/scalp.py [quel|etat [heures]|verifier|publier]")
    cmds[sys.argv[1]]()
