#!/usr/bin/env python3
"""La page scalping (site/scalping.html) : biais à 1, 2 et 3 jours, écrits dans site/scalping.json.

    python scripts/scalp.py quel            # quelle consigne suivre à cette heure
    python scripts/scalp.py etat [heures]   # passage court : biais en place, faits du jour, rendez-vous, titres récents
    python scripts/scalp.py verifier        # contrôle sortie/scalp.json
    python scripts/scalp.py publier         # calcule et écrit ; sans sortie/scalp.json, reprend seulement la grille

Le socle vient de la grille : faits de la case 1 jour pour 1 j, faits de la case 1 semaine pour 2 j et 3 j. Un passage court n'ajoute
que ce qui est arrivé depuis. Ces ajouts tombent dès qu'un passage complet refait la grille : il les a repris ou écartés."""
import contextlib, datetime as dt, hashlib, io, json, os, sys

import mesures
import page
from commun import DEVISES, ecrire_json, lire_json
from mesures import HZ_SCALP as HZ

SITE, SORTIE = os.path.join("site", "scalping.json"), os.path.join("sortie", "scalp.json")
SOCLE = {"1j": "1j", "2j": "1s", "3j": "1s"}
LONGUEURS = {"contexte": 170, "pourquoi": 130, "bascule": 110, "fait": 160}
COURTES = ["cboe_vix", "fred_DCOILBRENTEU", "fred_DCOILWTICO", "fred_DGS2", "boe_courbes", "bis_directeurs"] + [f"rendements_{d}" for d in ("EUR", "JPY", "CAD", "AUD", "CHF")]
PARIS = page.MOMENT.tzinfo or dt.timezone(dt.timedelta(hours=1))
txt = page.txt


def moment(q):
    try:
        d = dt.datetime.fromisoformat(txt(q).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=PARIS)
    except ValueError:
        return None


def maintenant():
    return page.MOMENT if page.MOMENT.tzinfo else page.MOMENT.replace(tzinfo=PARIS)


def cases():
    return (lire_json(page.GRILLE, {}) or {}).get("cases") or {}


def dernier_complet(vc):
    """Heure à laquelle la grille a refait ses cases à 1 jour."""
    l = [m for d in DEVISES for m in [moment((vc.get(d) or {}).get("1j", {}).get("revu"))] if m]
    return max(l) if l else dt.datetime.min.replace(tzinfo=dt.timezone.utc)


def en_place(vieux, vc):
    """Faits des passages courts encore valables : plus récents que la dernière grille."""
    lim = dernier_complet(vc)
    return [f for f in (vieux or {}).get("ajouts") or [] if (m := moment(f.get("ecrit"))) and m > lim]


def controler(pub):
    err, sens = [], {"pour", "contre"}
    lim = maintenant() - dt.timedelta(hours=30)
    for i, f in enumerate(pub.get("faits") or [], 1):
        n = f"fait {i}"
        if f.get("devise") not in DEVISES:
            err.append(f"{n} : devise inconnue « {f.get('devise')} »")
        if f.get("sens") not in sens:
            err.append(f"{n} : sens « pour » ou « contre »")
        if f.get("poids") not in ("faible", "moyen", "fort"):
            err.append(f"{n} : poids faible, moyen ou fort")
        if f.get("duree") not in (1, 2, 3):
            err.append(f"{n} : duree 1, 2 ou 3 (jours pendant lesquels le fait compte)")
        for k in ("fait", "canal", "source"):
            if not txt(f.get(k)):
                err.append(f"{n} : « {k} » vide")
        if len(txt(f.get("fait"))) > LONGUEURS["fait"]:
            err.append(f"{n} : fait trop long ({len(txt(f['fait']))} caractères, {LONGUEURS['fait']} au plus)")
        if not txt(f.get("lien")).startswith("https://"):
            err.append(f"{n} : lien https obligatoire")
        m = moment(f.get("heure"))
        if not m:
            err.append(f"{n} : heure au format 2026-12-28T15:30")
        elif not lim <= m <= maintenant() + dt.timedelta(minutes=5):
            err.append(f"{n} : heure {f['heure']} hors des 30 dernières heures")
    for k in ("pourquoi", "bascule"):
        for d, t in (pub.get(k) or {}).items():
            if d not in DEVISES or not txt(t) or len(txt(t)) > LONGUEURS[k]:
                err.append(f"{k} {d} : devise inconnue, texte vide ou plus de {LONGUEURS[k]} caractères")
    if len(txt(pub.get("contexte"))) > LONGUEURS["contexte"]:
        err.append(f"contexte : {LONGUEURS['contexte']} caractères au plus")
    connus = {f["id"] for f in (lire_json(SITE, {}) or {}).get("ajouts") or []}
    err += [f"retirer : « {x} » inconnu" for x in pub.get("retirer") or [] if x not in connus]
    return err


def series_courtes():
    """Passage court : une dizaine de sources au lieu de cent, seulement si la collecte complète n'a pas tourné."""
    if lire_json(os.path.join("donnees", "series.json"), None):
        return
    import sources
    brut = {}
    with contextlib.redirect_stderr(io.StringIO()):
        for _, s, _ in sources.tout_executer(COURTES):
            for c, x in s.items():
                if c not in brut or max(x) > max(brut[c]):
                    brut[c] = x
    mesures.garder(brut)
    print(f"séries courtes : {len(brut)} relues", file=sys.stderr)


def rendez_vous(vieux):
    """Annonces des quatre prochains jours, importance moyenne ou forte, plus celles retenues dans la grille."""
    m, l = maintenant(), {}
    fin = m + dt.timedelta(days=4)
    for e in lire_json(os.path.join("donnees", "calendrier.json"), []) or []:
        q = moment(txt(e.get("quand")).replace(" ", "T"))
        if q and m - dt.timedelta(hours=12) <= q <= fin:
            l[(q, e["devise"], txt(e["titre"]))] = {"t": q.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "dev": e["devise"], "titre": txt(e["titre"]), "fort": e.get("importance") == "forte",
                                                    "prevu": txt(e.get("consensus")), "prec": txt(e.get("precedent"))}
    if not l:
        l = {(moment(e["t"]), e["dev"], e["titre"]): e for e in (vieux or {}).get("ev") or [] if moment(e["t"]) and moment(e["t"]) >= m - dt.timedelta(hours=12)}
    pris = {(q, d) for q, d, _ in l}
    for e in (lire_json(page.GRILLE, {}) or {}).get("agenda") or []:
        q = moment(e.get("quand"))
        if q and m - dt.timedelta(hours=12) <= q <= fin and (q, e.get("devise")) not in pris:
            l[(q, e["devise"], txt(e["evenement"]))] = {"t": q.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "dev": e["devise"], "titre": txt(e["evenement"]), "fort": True, "prevu": txt(e.get("attendu")), "prec": ""}
    return [l[k] for k in sorted(l, key=lambda k: (k[0], k[1]))]


def fiabilite():
    t, s = lire_json(os.path.join("site", "test.json"), {}) or {}, lire_json(os.path.join("site", "seance.json"), {}) or {}
    r = {h: {k: x.get(k) for k in ("pct", "bas", "haut", "n")} for h in HZ for x in [(t.get("h") or {}).get(h)] if x}
    p = (s.get("direct") or {}).get("s") or {}
    if p.get("jours", 0) < 60:
        p = s.get("passe") or {}
    if p.get("n"):
        r["seance"] = {k: p.get(k) for k in ("pct", "bas", "haut", "n", "jours")}
    return r


def composer(pub, vieux):
    vc, ecrit = cases(), maintenant().isoformat(timespec="minutes")
    retirer = set(pub.get("retirer") or [])
    ajouts = [f for f in en_place(vieux, vc) if f["id"] not in retirer]
    for f in pub.get("faits") or []:
        x = {k: txt(f.get(k)) for k in ("devise", "sens", "poids", "fait", "canal", "source", "lien", "heure", "donnee")}
        x["id"] = hashlib.sha1((x["devise"] + x["fait"].lower()).encode()).hexdigest()[:6]
        ajouts = [a for a in ajouts if a["id"] != x["id"]] + [{**x, "duree": f["duree"], "ecrit": ecrit}]
    mes = mesures.du_passage(HZ)
    res = {d: {} for d in DEVISES}
    for k, h in enumerate(HZ, 1):
        net = {}
        for d in DEVISES:
            c = (vc.get(d) or {}).get(SOCLE[h]) or {}
            pc = [(c.get(s) or []) + [a for a in ajouts if a["devise"] == d and a["sens"] == s and a["duree"] >= k] for s in ("pour", "contre")]
            net[d] = page.total(pc[0], h) - page.total(pc[1], h)
        pts = {d: mes.get(h, {}).get(d, {}).get("pts", 0) for d in DEVISES}
        for d, s in mesures.assembler(pts, net).items():
            res[d][h] = {"s": s, "m": round(pts[d]), "f": s - round(pts[d])}
    lim = dernier_complet(vc)
    for d in DEVISES:
        c, a = (vc.get(d) or {}).get("1j") or {}, ((vieux or {}).get("devises") or {}).get(d) or {}
        neuf = (m := moment(a.get("le"))) and m > lim
        for k, champ in (("pourquoi", "court"), ("bascule", "bascule")):
            n = txt((pub.get(k) or {}).get(d))
            res[d][k] = n or (a.get(k) if neuf else None) or txt(c.get(champ))
        res[d]["le"] = ecrit if (pub.get("pourquoi") or {}).get(d) else a.get("le") if neuf else c.get("revu") or ecrit
        poids = {"fort": 3, "moyen": 2, "faible": 1}
        l = [{**{k: a_[k] for k in ("fait", "poids", "source", "lien", "sens", "id")}, "t": a_["heure"], "neuf": 1} for a_ in ajouts if a_["devise"] == d]
        l += sorted(({"fait": f["fait"], "poids": f["poids"], "source": f["source"], "lien": f["lien"], "sens": s, "t": f.get("date", "")} for s in ("pour", "contre") for f in c.get(s) or []
                     if txt(f["poids"]).lower() in poids and not f.get("mesure")), key=lambda f: -poids[txt(f["poids"]).lower()])
        res[d]["faits"] = l[:6]
    histo = ((vieux or {}).get("histo") or [])[-119:] + [[ecrit, [res[d]["1j"]["s"] for d in DEVISES]]]
    ctx = txt(pub.get("contexte")) or ((vieux or {}).get("contexte") if en_place(vieux, vc) else "") or ""
    return {"maj": ecrit, "complet": lim.isoformat(timespec="minutes") if lim.year > 1 else None, "contexte": ctx, "ordre": DEVISES, "devises": res, "ajouts": ajouts,
            "ev": rendez_vous(vieux), "fiab": fiabilite(), "histo": histo}


def montrer(r):
    print("| devise | " + " | ".join(f"{h} (mesures, faits)" for h in HZ) + " |\n" + "|---" * 4 + "|")
    for d in sorted(DEVISES, key=lambda d: -r["devises"][d]["1j"]["s"]):
        print(f"| {d} | " + " | ".join("{s:+d} ({m:+d}, {f:+d})".format(**r["devises"][d][h]) for h in HZ) + " |")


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
    series_courtes()
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            donnees.cmd_calendrier()
    except SystemExit:
        print("calendrier indisponible : les rendez-vous déjà connus restent affichés")
    vieux = lire_json(SITE, {}) or {}
    r = composer({}, vieux)
    m = maintenant()
    print(f"{m:%d/%m/%Y %H:%M}, dernière grille : {(r['complet'] or 'jamais')[:16]}\n")
    montrer(r)
    print("\nAjouts des passages courts encore comptés :" + ("" if r["ajouts"] else " aucun"))
    for a in r["ajouts"]:
        print(f"- {a['id']} {a['devise']} {a['sens']} {a['poids']}, {a['duree']} j : {a['fait']}")
    print("\nRendez-vous des 36 prochaines heures (UTC) :")
    for e in r["ev"]:
        if m <= moment(e["t"]) <= m + dt.timedelta(hours=36):
            print(f"- {e['t']} {e['dev']} {'FORT ' if e['fort'] else ''}{e['titre']} (attendu {e['prevu'] or '—'}, précédent {e['prec'] or '—'})")
    h = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    print(f"\nTitres des {h} dernières heures :")
    sources.cmd_fil(h)


def cmd_verifier():
    pub = lire_sortie()
    err = controler(pub)
    print("\n".join(err) if err else f"{len(pub.get('faits') or [])} fait(s) valides")
    if not err:
        montrer(composer(pub, lire_json(SITE, {}) or {}))
    sys.exit(1 if err else 0)


def cmd_publier():
    pub = lire_sortie()
    err = controler(pub)
    if err:
        sys.exit("refusé :\n" + "\n".join(err))
    r = composer(pub, lire_json(SITE, {}) or {})
    ecrire_json(SITE, r)
    if pub:
        os.replace(page.chemin(SORTIE), page.chemin(SORTIE + ".fait"))
    montrer(r)
    print(f"scalping : {len(r['ajouts'])} ajout(s), {len(r['ev'])} rendez-vous")


if __name__ == "__main__":
    cmds = {"quel": cmd_quel, "etat": cmd_etat, "verifier": cmd_verifier, "publier": cmd_publier}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        sys.exit("usage : python scripts/scalp.py [quel|etat [heures]|verifier|publier]")
    cmds[sys.argv[1]]()
