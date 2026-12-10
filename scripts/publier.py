"""Publie sur Discord le contenu préparé par Claude dans sortie/publication.json.

Usage :
    python scripts/publier.py               # publication normale
    python scripts/publier.py --test        # un seul message de test dans #alertes
    python scripts/publier.py --simulation  # aucun appel réseau : affiche ce qui serait envoyé

Ce script :
- fabrique les graphiques avec QuickChart (et met des barres de texte si QuickChart échoue) ;
- publie un nouveau message par salon puis supprime l'ancien (pour que Discord notifie) ;
- mentionne le rôle DISCORD_ROLE seulement quand c'est demandé, sinon envoie en silencieux ;
- garde les identifiants des messages et les alertes non envoyées dans etat.json ;
- n'affiche JAMAIS les adresses des webhooks ;
- se termine avec un code non nul si un envoi a échoué.
"""
import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import (COULEURS, DEVISES, NIVEAUX, biais_depuis_etat, chemin,  # noqa: E402
                    ecrire_json, erreur, lire_json)

UA = "DiscordBot (https://github.com/elie08am-sudo/biais-fx, 2.0)"
FOND = "#2b2d31"
TEXTE = "#dbdee1"
GRILLE = "#3f4147"
GRIS_AVANT = "#6d6f78"
VERT = "#34a853"
ROUGE = "#ea4335"
GRIS = "#9aa0a6"
LIMITE = 2000
SALONS_PERMANENTS = ["TABLEAU", *DEVISES, "TAUX", "AGENDA", "POSITIONNEMENT"]

SIMULATION = False
JOURNAL = []  # lignes du compte rendu, sans aucune adresse
IGNORES = []  # salons sans webhook configuré


class WebhookMort(Exception):
    pass


class EchecEnvoi(Exception):
    pass


class SalonNonConfigure(Exception):
    pass


ESSENTIELS = {"TABLEAU", "ALERTES"}


def noter(ligne):
    JOURNAL.append(ligne)
    print(ligne)


# ---------------------------------------------------------------- réseau

def adresse(salon):
    url = os.environ.get(f"DISCORD_{salon}", "").strip()
    if not url or url == "COLLE_ICI" or not url.startswith("https://"):
        return None
    return url


def empreinte(salon):
    url = adresse(salon) or ""
    return hashlib.sha256(url.encode()).hexdigest()[:16]


def requete(methode, url, corps=None, type_contenu=None, essais=3):
    """Renvoie (statut, corps). Gère le 429 en attendant retry_after."""
    entetes = {"User-Agent": UA}
    if type_contenu:
        entetes["Content-Type"] = type_contenu
    for essai in range(essais + 1):
        req = urllib.request.Request(url, data=corps, method=methode, headers=entetes)
        try:
            with urllib.request.urlopen(req, timeout=30) as rep:
                return rep.status, rep.read()
        except urllib.error.HTTPError as e:
            contenu = e.read()
            if e.code == 429 and essai < essais:
                attente = 2.0
                try:
                    attente = float(json.loads(contenu).get("retry_after", attente))
                except (ValueError, AttributeError):
                    attente = float(e.headers.get("Retry-After", attente) or attente)
                time.sleep(min(attente, 30) + 0.2)
                continue
            return e.code, contenu
        except urllib.error.URLError as e:
            if essai < essais:
                time.sleep(2)
                continue
            return 0, str(e.reason).encode()
    return 0, b"trop d'essais"


def code_discord(corps):
    try:
        return json.loads(corps).get("code")
    except (ValueError, AttributeError):
        return None


def multipart(payload, fichiers):
    frontiere = uuid.uuid4().hex
    morceaux = []
    morceaux.append(
        f"--{frontiere}\r\nContent-Disposition: form-data; name=\"payload_json\"\r\n"
        f"Content-Type: application/json\r\n\r\n".encode()
        + json.dumps(payload, ensure_ascii=False).encode("utf-8") + b"\r\n")
    for i, (nom, octets) in enumerate(fichiers):
        morceaux.append(
            f"--{frontiere}\r\nContent-Disposition: form-data; name=\"files[{i}]\"; "
            f"filename=\"{nom}\"\r\nContent-Type: image/png\r\n\r\n".encode() + octets + b"\r\n")
    morceaux.append(f"--{frontiere}--\r\n".encode())
    return b"".join(morceaux), f"multipart/form-data; boundary={frontiere}"


def preparer_contenu(texte, mention):
    role = os.environ.get("DISCORD_ROLE", "").strip()
    payload = {}
    if mention and role.isdigit():
        texte = f"<@&{role}>\n{texte}"
        payload["allowed_mentions"] = {"parse": [], "roles": [role]}
    else:
        payload["allowed_mentions"] = {"parse": []}
        if not mention:
            payload["flags"] = 4096  # envoi silencieux
    if len(texte) > LIMITE:
        noter(f"  attention : texte raccourci de {len(texte)} à {LIMITE} caractères")
        texte = texte[: LIMITE - 1].rstrip() + "…"
    payload["content"] = texte
    return payload


def envoyer(salon, texte, mention=False, images=None):
    """Publie un message et renvoie son identifiant."""
    images = images or []
    payload = preparer_contenu(texte, mention)
    if SIMULATION:
        noter(f"[simulation] #{salon.lower()} · {len(payload['content'])} caractères · "
              f"{len(images)} image(s) · {'mention' if mention else 'silencieux'}")
        return f"sim-{salon}-{uuid.uuid4().hex[:6]}"
    url = adresse(salon)
    if not url:
        if salon in ESSENTIELS:
            raise EchecEnvoi(f"variable DISCORD_{salon} absente ou égale à COLLE_ICI")
        raise SalonNonConfigure(f"variable DISCORD_{salon} absente : salon ignoré")
    if images:
        payload["attachments"] = [{"id": i, "filename": n} for i, (n, _) in enumerate(images)]
        corps, type_c = multipart(payload, images)
    else:
        corps, type_c = json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json"
    statut, rep = requete("POST", url + "?wait=true", corps, type_c)
    time.sleep(0.6)
    if statut == 200:
        return json.loads(rep)["id"]
    code = code_discord(rep)
    if statut in (401, 404) or code == 10015:
        raise WebhookMort(f"webhook DISCORD_{salon} refusé ou supprimé (HTTP {statut}, code {code})")
    raise EchecEnvoi(f"HTTP {statut}, code Discord {code}")


def supprimer(salon, identifiant):
    if not identifiant or SIMULATION:
        return
    url = adresse(salon)
    if not url:
        return
    statut, rep = requete("DELETE", f"{url}/messages/{identifiant}")
    time.sleep(0.4)
    if statut in (200, 204):
        return
    if code_discord(rep) == 10008:
        return  # déjà supprimé à la main
    noter(f"  attention : ancien message de #{salon.lower()} non supprimé (HTTP {statut})")


# ---------------------------------------------------------------- graphiques

def quickchart(config, hauteur=420):
    if SIMULATION:
        return b"\x89PNG-simulation"
    corps = json.dumps({
        "version": "4", "format": "png", "width": 800, "height": hauteur,
        "backgroundColor": FOND, "chart": config,
    }).encode()
    statut, rep = requete("POST", "https://quickchart.io/chart", corps, "application/json", essais=1)
    time.sleep(1)
    if statut == 200 and rep[:4] == b"\x89PNG":
        return rep
    noter(f"  attention : QuickChart a échoué (HTTP {statut})")
    return None


def options_base(titre, sous_titre=None, horizontal=False, echelle=None):
    axe_valeur = {"ticks": {"color": TEXTE}, "grid": {"color": GRILLE}}
    if echelle:
        axe_valeur.update(echelle)
    axe_cat = {"ticks": {"color": TEXTE, "font": {"size": 14}}, "grid": {"display": False}}
    plugins = {
        "legend": {"labels": {"color": TEXTE}},
        "title": {"display": True, "text": titre, "color": TEXTE, "font": {"size": 18},
                  "padding": {"bottom": 6}},
    }
    if sous_titre:
        plugins["subtitle"] = {"display": True, "text": sous_titre, "color": GRIS,
                               "padding": {"bottom": 14}}
    opts = {"plugins": plugins, "layout": {"padding": {"top": 10, "right": 24}}}
    if horizontal:
        opts["indexAxis"] = "y"
        opts["scales"] = {"x": axe_valeur, "y": axe_cat}
    else:
        opts["scales"] = {"x": axe_cat, "y": axe_valeur}
    return opts


def graphe_biais(biais, horodatage):
    scores = [biais.get(d, 0) for d in DEVISES]
    labels = [f"{d}  ·  {NIVEAUX[s]}" for d, s in zip(DEVISES, scores)]
    opts = options_base(f"Biais FX 7-14 j · {horodatage}", "de -3 (Fortement baissier) à +3 (Fortement haussier)",
                        horizontal=True, echelle={"min": -3, "max": 3, "ticks": {"color": TEXTE, "stepSize": 1}})
    opts["plugins"]["legend"] = {"display": False}
    return {"type": "bar", "data": {"labels": labels, "datasets": [{
        "data": scores, "backgroundColor": [COULEURS[s] for s in scores], "borderRadius": 4}]},
        "options": opts}


def fmt(x):
    return f"{x:.1f}".replace(".", ",")


def graphe_taux(info):
    issues = [i for i in info.get("issues", []) if i.get("aujourdhui") is not None]
    if not issues or all(i.get("hier") is None for i in issues):
        return None
    labels, hier, auj = [], [], []
    for i in issues:
        h, a = i.get("hier"), i["aujourdhui"]
        var = "" if h is None else f" ({'+' if a - h >= 0 else ''}{fmt(a - h)} pts)"
        labels.append([i["issue"], f"{fmt(a)} %{var}"])
        hier.append(h)
        auj.append(a)
    principale = max(issues, key=lambda i: i["aujourdhui"])
    titre = f"{info.get('banque', '?')} · réunion du {info.get('reunion', '?')} · {principale['issue']} {fmt(principale['aujourdhui'])} %"
    opts = options_base(titre, f"Probabilité hier et aujourd'hui · source : {info.get('source', '?')}",
                        echelle={"min": 0, "max": 100})
    return {"type": "bar", "data": {"labels": labels, "datasets": [
        {"label": "hier", "data": hier, "backgroundColor": GRIS_AVANT, "borderRadius": 4},
        {"label": "aujourd'hui", "data": auj, "backgroundColor": "#5b8def", "borderRadius": 4},
    ]}, "options": opts}


def graphe_avis(dev, avis, date):
    h, n, b = (int(avis.get(k, 0) or 0) for k in ("haussiers", "neutres", "baissiers"))
    if h + n + b == 0:
        return None
    m = max(h, b, 1) + 1
    opts = options_base(f"{dev} · avis des analystes sur 7 jours · {date}",
                        f"{avis.get('organisations', h + n + b)} organisations · + {n} neutre(s)",
                        horizontal=True, echelle={"min": -m, "max": m, "ticks": {"color": TEXTE, "stepSize": 1}})
    opts["scales"]["x"]["stacked"] = True
    opts["scales"]["y"]["stacked"] = True
    return {"type": "bar", "data": {"labels": [f"◄ baissiers {b}  |  haussiers {h} ►"], "datasets": [
        {"label": "baissiers", "data": [-b], "backgroundColor": ROUGE, "borderRadius": 4},
        {"label": "haussiers", "data": [h], "backgroundColor": VERT, "borderRadius": 4},
    ]}, "options": opts}


def graphe_chemin(chemin_taux, date):
    lignes = [c for c in chemin_taux if c.get("maintenant") is not None]
    if not lignes:
        return None
    labels = [c["banque"] for c in lignes]
    avant = [c.get("il_y_a_7j") for c in lignes]
    maint = [c["maintenant"] for c in lignes]
    opts = options_base(f"Hausses (+) et baisses (-) pricées sur 6 mois, en pb · {date}",
                        "gris : il y a 7 jours · couleur : maintenant")
    return {"type": "bar", "data": {"labels": labels, "datasets": [
        {"label": "il y a 7 jours", "data": avant, "backgroundColor": GRIS_AVANT, "borderRadius": 4},
        {"label": "maintenant", "data": maint,
         "backgroundColor": [VERT if v >= 0 else ROUGE for v in maint], "borderRadius": 4},
    ]}, "options": opts}


def graphe_positionnement(lignes, date):
    lignes = [l for l in lignes if l.get("net_pct_oi") is not None]
    if not lignes:
        return None
    labels = [f"{l['devise']}  ({'+' if (l.get('var_1sem') or 0) >= 0 else ''}{fmt(l.get('var_1sem') or 0)} sur 1 sem.)" for l in lignes]
    vals = [l["net_pct_oi"] for l in lignes]
    couleurs = []
    for l in lignes:
        c = l.get("centile_3ans")
        extreme = c is not None and (c >= 90 or c <= 10)
        couleurs.append("#a50e0e" if extreme else (VERT if l["net_pct_oi"] >= 0 else ROUGE))
    m = max(abs(v) for v in vals) * 1.15 + 1
    opts = options_base(f"Positionnement spéculatif · CFTC du {date}",
                        "position nette des leveraged funds en % de l'intérêt ouvert · rouge foncé = extrême sur 3 ans",
                        horizontal=True, echelle={"min": -m, "max": m})
    opts["plugins"]["legend"] = {"display": False}
    return {"type": "bar", "data": {"labels": labels, "datasets": [{
        "data": vals, "backgroundColor": couleurs, "borderRadius": 4}]}, "options": opts}


def graphe_performance(lignes, semaine):
    lignes = [l for l in lignes if l.get("variation") not in (None, "")]
    if not lignes:
        return None
    labels, vals, couleurs = [], [], []
    for l in lignes:
        b = l.get("biais_debut")
        try:
            s = int(b)
            couleur, nom = COULEURS[s], NIVEAUX[s]
        except (TypeError, ValueError, KeyError):
            couleur, nom = GRIS, "biais inconnu"
        labels.append(f"{l['devise']} · {nom}")
        vals.append(float(l["variation"]))
        couleurs.append(couleur)
    m = max(abs(v) for v in vals) * 1.2 + 0.1
    opts = options_base(f"Biais et résultat · semaine {semaine}",
                        "variation face aux 7 autres devises (taux BCE) · couleur = biais du début de semaine",
                        horizontal=True, echelle={"min": -m, "max": m})
    opts["plugins"]["legend"] = {"display": False}
    return {"type": "bar", "data": {"labels": labels, "datasets": [{
        "data": vals, "backgroundColor": couleurs, "borderRadius": 4}]}, "options": opts}


def barre_texte(valeur, maximum, largeur=20):
    if maximum <= 0:
        return "░" * largeur
    plein = max(0, min(largeur, round(abs(valeur) / maximum * largeur)))
    return "█" * plein + "░" * (largeur - plein)


def secours_taux(info):
    lignes = [f"{info.get('banque', '?')} · {info.get('reunion', '?')}"]
    for i in info.get("issues", []):
        a = i.get("aujourdhui")
        if a is None:
            continue
        h = i.get("hier")
        lignes.append(f"{i['issue'][:16]:<16} {barre_texte(a, 100)} {fmt(a)} %"
                      + ("" if h is None else f" (hier {fmt(h)})"))
    return "\n".join(lignes)


def image(nom, config, secours_texte=None):
    """Renvoie (fichiers, texte_de_secours)."""
    if config is None:
        return [], ""
    png = quickchart(config)
    if png:
        return [(nom, png)], ""
    return [], (f"\n```\n{secours_texte}\n```" if secours_texte else "")


# ---------------------------------------------------------------- publication

def publier_permanent(etat, salon, texte, mention, images, erreurs, morts):
    ids = etat.setdefault("messages_discord", {})
    if salon in morts:
        return
    try:
        nouvel_id = envoyer(salon, texte, mention, images)
    except SalonNonConfigure as e:
        IGNORES.append(f"#{salon.lower()}")
        noter(f"ignoré #{salon.lower()} : {e}")
        return
    except WebhookMort as e:
        morts.add(salon)
        erreurs.append(str(e))
        noter(f"ÉCHEC #{salon.lower()} : {e}")
        return
    except EchecEnvoi as e:
        erreurs.append(f"#{salon.lower()} : {e}")
        noter(f"ÉCHEC #{salon.lower()} : {e}")
        return
    ancien = ids.get(salon)
    ids[salon] = nouvel_id
    if not SIMULATION:
        ecrire_json("etat.json", etat)  # on garde l'identifiant tout de suite
    supprimer(salon, ancien)
    noter(f"ok #{salon.lower()}")


def mode_test(etat):
    biais = biais_depuis_etat(etat) or {d: 0 for d in DEVISES}
    fichiers, secours = image("biais.png", graphe_biais(biais, "test"))
    texte = "🧪 **Test d'alerte** : la mention, l'envoi et les graphiques fonctionnent." + secours
    try:
        envoyer("ALERTES", texte, mention=True, images=fichiers)
    except (WebhookMort, EchecEnvoi) as e:
        erreur(f"le test a échoué : {e}")
    noter("ok : test envoyé dans #alertes")


def main():
    global SIMULATION
    p = argparse.ArgumentParser()
    p.add_argument("--test", action="store_true")
    p.add_argument("--simulation", action="store_true")
    p.add_argument("--source", default="sortie/publication.json")
    args = p.parse_args()
    SIMULATION = args.simulation

    etat = lire_json("etat.json", {}) or {}
    if args.test:
        mode_test(etat)
        return

    pub = lire_json(args.source)
    if not pub:
        erreur(f"{args.source} est absent : Claude doit l'écrire avant de lancer ce script.")

    erreurs, morts = [], set()
    # Un webhook refusé n'est plus réessayé tant que son adresse n'a pas changé.
    anciens_morts = etat.get("webhooks_morts", {})
    if isinstance(anciens_morts, dict):
        for salon, emp in anciens_morts.items():
            if emp == empreinte(salon):
                morts.add(salon)
                erreurs.append(f"#{salon.lower()} ignoré : webhook refusé lors d'un passage précédent, "
                               f"recrée-le et remplace DISCORD_{salon}")
    horo = pub.get("horodatage_court", pub.get("horodatage", ""))

    # 1. Alertes : d'abord celles en attente, puis les nouvelles. Elles ne sont jamais supprimées.
    a_envoyer = list(etat.get("alertes_en_attente", [])) + list(pub.get("alertes", []))
    restantes = []
    for texte in a_envoyer:
        if "ALERTES" in morts:
            restantes.append(texte)
            continue
        try:
            envoyer("ALERTES", texte, mention=True)
            noter("ok alerte envoyée")
        except (WebhookMort, EchecEnvoi) as e:
            restantes.append(texte)
            erreurs.append(f"#alertes : {e}")
            noter(f"ÉCHEC alerte : {e}")
    etat["alertes_en_attente"] = restantes

    # 2. Tableau
    tab = pub.get("tableau")
    if tab:
        fichiers, secours = image("biais.png", graphe_biais(tab.get("biais", {}), horo))
        perf = pub.get("performance")
        if perf and perf.get("lignes"):
            f2, s2 = image("performance.png", graphe_performance(perf["lignes"], perf.get("semaine", "")))
            fichiers += f2
            secours += s2
        texte = f"```\n{tab['texte'].strip()}\n```" + secours
        publier_permanent(etat, "TABLEAU", texte, tab.get("mention", True), fichiers, erreurs, morts)

    # 3. Salons des devises
    for dev in DEVISES:
        bloc = (pub.get("devises") or {}).get(dev)
        if not bloc:
            continue
        fichiers, secours = [], ""
        taux = bloc.get("taux")
        if taux:
            f, s = image(f"taux_{dev}.png", graphe_taux(taux), secours_taux(taux))
            fichiers += f
            secours += s
        avis = bloc.get("avis")
        if avis:
            f, _ = image(f"avis_{dev}.png", graphe_avis(dev, avis, horo))
            fichiers += f
        publier_permanent(etat, dev, bloc["texte"].strip() + secours, bloc.get("mention", False),
                          fichiers, erreurs, morts)

    # 4. Salons thématiques
    t = pub.get("taux")
    if t:
        f, _ = image("chemin_taux.png", graphe_chemin(t.get("chemin", []), horo))
        publier_permanent(etat, "TAUX", t["texte"].strip(), t.get("mention", False), f, erreurs, morts)
    a = pub.get("agenda")
    if a:
        publier_permanent(etat, "AGENDA", a["texte"].strip(), a.get("mention", False), [], erreurs, morts)
    pos = pub.get("positionnement")
    if pos:
        f, _ = image("positionnement.png", graphe_positionnement(pos.get("lignes", []), pos.get("date", "")))
        publier_permanent(etat, "POSITIONNEMENT", pos["texte"].strip(), pos.get("mention", False), f, erreurs, morts)

    etat["webhooks_morts"] = {s: empreinte(s) for s in sorted(morts)}
    if not SIMULATION:
        ecrire_json("etat.json", etat)

    print("\n=== RÉSUMÉ DES ENVOIS ===")
    if IGNORES:
        print("Salons ignorés (pas de webhook configuré) : " + ", ".join(IGNORES))
    if erreurs:
        for e in erreurs:
            print(f"- {e}")
        print(f"{len(erreurs)} échec(s). Alertes en attente : {len(restantes)}.")
        sys.exit(2)
    print("Tous les envois ont réussi.")


if __name__ == "__main__":
    main()
