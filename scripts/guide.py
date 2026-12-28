"""Le guide vivant : ce que les résultats apprennent au bot, refait à chaque passage.

Appelé par page.py après chaque publication, revue ou bilan. Il lit les registres (cases, cours, preuves, causes,
contrôles), repère les erreurs qui se répètent, juge les règles en place et écrit :
    GUIDE.md          lu par le bot au début du raisonnement
    site/guide.json   affiché dans l'onglet Journal

Une erreur isolée n'est pas une leçon : un biais juste 55 fois sur 100 se trompe 45 fois. Une règle ne naît donc que
d'un motif répété, reste à l'essai tant qu'elle n'a pas 20 observations, et part si elle n'améliore rien.
Tous les seuils de ce fichier sont des conventions personnelles.
"""
import datetime as dt
import re

import journal

ESSAI, MAX_REGLES = 20, 12
COURTES = ("1j", "1s", "2s", "1m")
COLS_REGLES = ["id", "ne_le", "motif", "devises", "canal", "regle", "statut", "avant_ok", "avant_n", "apres_ok", "apres_n", "juge_le"]
COLS_CONTROLES = ["date", "categorie", "n"]
CATEGORIES = [("chiffre inexact", r"aucun chiffre du texte"), ("donnée lente à courte échéance", r"statistique déjà connue"),
              ("fait trop ancien", r"trop ancien"), ("niveau et poids en désaccord", r"le calcul donne"),
              ("changement sans raison", r"« changement »"), ("donnée absente de la collecte", r"absente de la collecte"),
              ("source incomplète", r"il manque"), ("avis présenté comme un fait", r"pas l'avis"),
              ("analyse technique", r"analyse technique"), ("égalités en série", r"égalités parfaites"),
              ("aucun fait fort", r"aucun fait fort"), ("rendez-vous oublié", r"^agenda"),
              ("trop peu de faits", r"attendus à cette échéance"), ("raisonnement sur une seule idée", r"canaux différents"),
              ("case due non traitée", r"due\(s\) et absente"), ("panier déséquilibré", r"somme des 8")]


def categorie(message):
    m = re.sub(r"^[A-Z]{3} [^:]+: ", "", message)
    return next((c for c, r in CATEGORIES if re.search(r, m)), "autre")


def observations(notes, preuves):
    """Périodes closes, échéances courtes : [(premier jour, devise, canal, juste ?, canaux présents)].
    canal vide : le biais lui-même. Sinon : le sens net des faits de ce canal."""
    par, res = {}, []
    for l in preuves:
        par.setdefault((l["devise"], l["horizon"]), {}).setdefault(l.get("effet") or l["date"], []).append(l)
    for h in COURTES:
        for p in notes.get(h, []):
            if not p["fini"]:
                continue
            for x in p["l"]:
                g = par.get((x["d"], h), {})
                e = max((k for k in g if k <= p["jour0"]), default=None)
                tous = frozenset(l["canal"].strip().lower() for l in g.get(e, []))
                if x["n"]:
                    res.append((p["jour0"], x["d"], "", x["v"] == "oui", tous))
                net = {}
                for l in g.get(e, []):
                    c = l["canal"].strip().lower()
                    net[c] = net.get(c, 0) + int(l["sens"]) * journal.POIDS.get(l["poids"], 0)
                res += [(p["jour0"], x["d"], c, x["mvt"] * s > 0, tous) for c, s in net.items() if s]
    return res


def compter(obs, devises, canal, debut=None, fin=None, avec=""):
    """(justes, total). avec : ne garder que les cases où ce canal figurait."""
    l = [o[3] for o in obs if o[2] == canal and (not avec or avec in o[4]) and (not devises or o[1] in devises) and (not debut or o[0] >= debut) and (not fin or o[0] < fin)]
    return sum(l), len(l)


def juger(regle, obs, auj):
    """Statut d'une règle : réussite des BIAIS qu'elle concerne, depuis qu'elle existe et avant. Juger le canal lui-même
    ne dirait rien : baisser le poids d'un canal trompeur ne le rend pas juste, mais doit rendre le biais plus juste."""
    dev, canal = [d for d in regle["devises"].split() if d], regle["canal"]
    a_ok, a_n = compter(obs, dev, "", fin=regle["ne_le"], avec=canal)
    p_ok, p_n = compter(obs, dev, "", debut=regle["ne_le"], avec=canal)
    regle.update(avant_ok=a_ok, avant_n=a_n, apres_ok=p_ok, apres_n=p_n)
    if regle["statut"] == "retirée" or p_n < ESSAI:
        return regle
    t, ref = p_ok / p_n, a_ok / a_n if a_n >= 10 else .5
    nouveau = "gardée" if t >= .55 and t >= ref else "retirée" if t <= .45 or t < ref - .05 or p_n >= 2 * ESSAI else "à l'essai"
    if nouveau != regle["statut"]:
        regle.update(statut=nouveau, juge_le=auj)
    return regle


def motifs(notes, revues, obs, auj):
    """Erreurs qui se répètent : [(id, phrase, chiffres)]."""
    res = []
    for d in journal.DEVISES:
        ok, n = compter(obs, [d], "")
        if n >= 15 and ok / n <= .35:
            res.append((f"devise:{d}", f"{d} : le biais se trompe trop souvent", f"{ok}/{n}"))
            continue
        s = [x["v"] for p in notes.get("1s", []) if p["fini"] for x in p["l"] if x["d"] == d and x["n"]]
        if len(s) >= 4 and s[-4:] == ["non"] * 4:
            res.append((f"devise:{d}", f"{d} : quatre semaines de suite contre le biais", "0/4"))
    for c in sorted({o[2] for o in obs if o[2]}):
        ok, n = compter(obs, [], c)
        if n >= 25 and ok / n <= .40:
            res.append((f"canal:{c}", f"Canal « {c} » : les faits pointent souvent dans le mauvais sens", f"{ok}/{n}"))
    t = {}
    trois_mois = (dt.date.fromisoformat(auj) - dt.timedelta(days=90)).isoformat()
    for r in revues:
        if r["date"] < trois_mois:
            continue
        t[(r["devise"], r["type"])] = t.get((r["devise"], r["type"]), 0) + 1
    res += [(f"cause:{d}:{c}", f"{d} : même cause d'erreur, « {c} »", str(n)) for (d, c), n in t.items() if n >= 3]
    nt = [x["v"] for p in notes.get("1s", []) if p["fini"] for x in p["l"] if not x["n"]]
    if len(nt) >= 12 and nt.count("manque") / len(nt) >= .4:
        res.append(("neutres", "Neutre à 1 semaine alors que la devise bouge fort", f"{nt.count('manque')}/{len(nt)}"))
    f = [journal.bilan(notes.get(h, [])).get("force", {}) for h in ("1s", "2s")]
    fort, faible = [sum(x.get(k, (0, 0, 0))[1] for x in f for k in ks) for ks in ((2, 3), (1,))]
    if fort >= 15 and faible >= 15:
        g = lambda ks, n: sum(x[k][1] * x[k][2] for x in f for k in ks if k in x) / n  # noqa: E731
        if g((2, 3), fort) < g((1,), faible):
            res.append(("force", "Les biais appuyés ne font pas mieux que les faibles", f"{fort} contre {faible}"))
    return res


def construire(notes, preuves, revues, controles, regles, sources, moment):
    """Tout le guide, plus les règles rejugées."""
    auj, obs = moment.date().isoformat(), observations(notes, preuves)
    regles = [juger(dict(r), obs, auj) for r in regles]
    recent = (moment.date() - dt.timedelta(days=30)).isoformat()
    pris = {r["motif"] for r in regles if r["statut"] != "retirée" or r["juge_le"] >= recent}
    mt = [{"id": i, "t": t, "n": n, "attente": i not in pris} for i, t, n in motifs(notes, revues, obs, auj)]
    ech = []
    for h in journal.HORIZONS:
        b = journal.bilan(notes.get(h, []))
        if not b["n"]:
            e = "aucune période close"
        elif "bas" not in b:
            e = "trop tôt"
        else:
            e = "mieux que le hasard" if b["bas"] > 50 else "pire que le hasard" if b["haut"] < 50 else "au niveau du hasard"
        ech.append({"h": h, "ok": b["ok"], "n": b["n"], "p": b["periodes"], "etat": e, "naif": b.get("naif_pct")})
    canaux = []
    for c in sorted({o[2] for o in obs if o[2]}):
        ok, n = compter(obs, [], c)
        if n >= 25:
            canaux.append({"c": c, "ok": ok, "n": n, "etat": "fiable" if ok / n >= .60 else "trompeur" if ok / n <= .40 else "neutre"})
    lim = (moment.date() - dt.timedelta(days=7)).isoformat()
    ct = {}
    for l in controles:
        if l["date"] > lim and l["categorie"] != "autre":
            ct[l["categorie"]] = ct.get(l["categorie"], 0) + int(l["n"])
    return {"maj": moment.isoformat(timespec="minutes"), "echeances": ech, "motifs": mt, "canaux": canaux,
            "regles": [{k: r[k] for k in COLS_REGLES} for r in regles], "controles": sorted(ct.items(), key=lambda x: -x[1]),
            "pannes": [{"n": s["nom"], "k": s["echecs_de_suite"]} for s in sources.values() if s.get("echecs_de_suite", 0) >= 3]}, regles


def en_texte(g, test=None, parts=None):
    noms = {"1j": "1 jour", "1s": "1 semaine", "2s": "2 semaines", "1m": "1 mois", "3m": "3 mois", "6m": "6 mois", "1a": "1 an"}
    t = [f"# GUIDE · {g['maj'][8:10]}/{g['maj'][5:7]}/{g['maj'][:4]} {g['maj'][11:16]}", "",
         "Refait par `scripts/guide.py` à chaque passage. Ne pas modifier à la main : ce serait effacé au passage suivant.", "", "## Règles à appliquer", ""]
    vives = [r for r in g["regles"] if r["statut"] != "retirée"]
    t += [f"- **{r['id']}** ({r['statut']}, {r['apres_ok']}/{r['apres_n']} depuis le {r['ne_le'][8:10]}/{r['ne_le'][5:7]}) · {r['devises'] or 'toutes'}"
          f"{' · ' + r['canal'] if r['canal'] else ''} · {r['regle']}" for r in vives] or ["Aucune."]
    mortes = [r for r in g["regles"] if r["statut"] == "retirée"]
    if mortes:
        t += ["", "## Règles retirées : ne plus les appliquer", ""] + [f"- {r['id']} · {r['regle']} ({r['apres_ok']}/{r['apres_n']})" for r in mortes[-10:]]
    att = [m for m in g["motifs"] if m["attente"]]
    t += ["", "## Erreurs répétées sans règle", ""] + ([f"- `{m['id']}` · {m['t']} ({m['n']})" for m in att] or ["Aucune."])
    t += ["", "## Où en est le bot", "", "| échéance | dans le sens | périodes closes | référence naïve | état |", "|---|---|---|---|---|"]
    t += [f"| {noms[e['h']]} | {e['ok']}/{e['n']} | {e['p']} | {'' if e['naif'] is None else str(round(e['naif'])) + ' %'} | {e['etat']} |" for e in g["echeances"]]
    if (test or {}).get("h"):
        t += ["", "## Mesures seules, rejouées sur le passé", "", "| échéance | dans le bon sens | intervalle à 95 % | les 2 premières moins les 2 dernières |", "|---|---|---|---|"]
        t += [f"| {noms[h]} | {x['pct']} % | {x['bas']} à {x['haut']} % | {x['ecart']:+.2f} % par période |".replace(".", ",") for h, x in test["h"].items() if h in noms and x.get("bas") is not None]
        bons = [f"{m['nom']} à {noms[h]} ({'dans le bon sens' if x['tient'] > 0 else 'à l’envers'}, {x['ic']:+.3f})".replace(".", ",") for m in test.get("seules", []) for h, x in m["h"].items() if h in noms and x["tient"]]
        nb = sum(h in noms for m in test.get("seules", []) for h in m["h"])
        if nb:
            t += ["", f"Mesure par mesure, {nb} cas testés, dont environ {max(1, round(nb * .02))} passeraient par hasard. Ressortent : " + ("; ".join(bons) or "aucune") + ". Ne change pas les poids pour autant : la décision revient au propriétaire."]
        t += ["", "Là où l'intervalle contient 50 %, les mesures ne battent pas le hasard : un petit score n'y dit presque rien, et seul un fait net justifie d'insister."]
    if g["canaux"]:
        t += ["", "Canaux : " + ", ".join(f"{c['c']} {c['ok']}/{c['n']} ({c['etat']})" for c in g["canaux"]) + ". Un canal trompeur ne porte pas de fait fort."]
    vus = [(h, [parts[p][h] for p in ("score", "mesures", "faits")]) for h in noms if parts and any(parts[p][h]["n"] for p in parts)]
    if vus:
        t += ["", "## Ce qui marche en direct : le score, les mesures seules, les faits seuls", "", "| échéance | score | mesures | faits |", "|---|---|---|---|"]
        t += [f"| {noms[h]} | " + " | ".join(f"{b['ok']}/{b['n']}" for b in l) + " |" for h, l in vus]
    if g["controles"]:
        t += ["", "## Erreurs relevées au contrôle, 7 jours", ""] + [f"- {c} : {n}" for c, n in g["controles"]]
    if g["pannes"]:
        t += ["", "Sources en panne depuis trois passages ou plus : " + ", ".join(f"{p['n']} ({p['k']})" for p in g["pannes"]) + "."]
    return "\n".join(t) + "\n"
