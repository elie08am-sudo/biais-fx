"""Publie sur Discord le contenu préparé par Claude dans sortie/publication.json.

Usage :
    python scripts/publier.py               # publication normale
    python scripts/publier.py --test        # un seul message de test dans #alertes
    python scripts/publier.py --simulation  # aucun appel réseau : affiche ce qui serait envoyé

Ce script :
- fabrique les graphiques avec QuickChart (et met des barres de texte si QuickChart échoue) ;
- publie un nouveau message par salon puis supprime l'ancien (pour que Discord notifie) ;
- mentionne le rôle DISCORD_ROLE seulement quand c'est demandé, sinon envoie en silencieux ;
- construit lui-même les messages des devises (points haussiers, baissiers, neutres,
  pourquoi ce degré, objections) à partir des champs de publication.json ;
- enregistre à chaque passage, AVANT d'envoyer : les probabilités dans taux.csv, chaque
  point d'argument dans arguments.csv, et une copie complète dans releves/ ;
- complète les valeurs passées des probabilités (1 j, 1 sem., 1 mois) avec taux.csv ;
- garde les identifiants des messages et les alertes non envoyées dans etat.json ;
- n'affiche JAMAIS les adresses des webhooks ;
- se termine avec un code non nul si un envoi a échoué.
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import (COULEURS, DEVISES, NIVEAUX, PASTILLES, SCORE_PAR_NOM,  # noqa: E402
                    biais_depuis_etat, chemin, ecrire_json, erreur, lire_json)

UA = "DiscordBot (https://github.com/elie08am-sudo/biais-fx, 2.0)"
# Thème unique pour tous les graphiques (fond clair, grille pointillée, bleus dégradés
# pour comparer dans le temps, comme le graphique de CME FedWatch).
# Un seul thème, en niveaux de gris : noir = le plus important ou le plus récent.
FOND = "#ffffff"
TEXTE = "#1a1a1a"
TEXTE_DOUX = "#5c5c5c"
GRILLE = "#e3e3e3"
BLEUS = {"actuel": "#1a1a1a", "1j": "#6e6e6e", "1s": "#a6a6a6", "1m": "#d4d4d4"}  # (nom historique)
LIBELLES_TEMPS = {"actuel": "Actuel", "1j": "1 j", "1s": "1 sem.", "1m": "1 mois"}
GRIS_AVANT = "#bdbdbd"
VERT = "#1a1a1a"   # hausse : gris très foncé (le sens se lit à gauche ou à droite de zéro)
ROUGE = "#8a8a8a"  # baisse : gris moyen
GRIS = "#c4c4c4"
FONCE = "#1a1a1a"
# Biais : plus le biais est marqué, plus la barre est foncée.
GRIS_BIAIS = {3: "#1a1a1a", 2: "#4a4a4a", 1: "#7a7a7a", 0: "#bdbdbd", -1: "#7a7a7a", -2: "#4a4a4a", -3: "#1a1a1a"}
SUPPRIMER_ANCIENS = False  # chaque passage publie de nouveaux messages ; l'historique reste visible
LIMITE = 2000
SALONS_PERMANENTS = ["TABLEAU", "GLOBAL", *DEVISES, "TAUX", "AGENDA", "POSITIONNEMENT"]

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

CACHE_IMAGES = {}


def quickchart(config, hauteur=420):
    """Fabrique l'image. Trois essais espacés (le service gratuit limite le débit), puis abandon."""
    if SIMULATION:
        return b"\x89PNG-simulation"
    corps = json.dumps({
        "version": "4", "format": "png", "width": 800, "height": hauteur,
        "backgroundColor": FOND, "chart": config,
    }).encode()
    cle = hashlib.sha256(corps).hexdigest()
    if cle in CACHE_IMAGES:
        return CACHE_IMAGES[cle]
    statut = None
    for attente in (0, 3, 8):
        time.sleep(attente)
        statut, rep = requete("POST", "https://quickchart.io/chart", corps, "application/json", essais=1)
        if statut == 200 and rep[:4] == b"\x89PNG":
            CACHE_IMAGES[cle] = rep
            time.sleep(1)
            return rep
    noter(f"  attention : QuickChart a échoué trois fois (HTTP {statut})")
    return None


def options_base(titre, sous_titre=None, horizontal=False, echelle=None, pourcent=False, titre_axe=None):
    axe_valeur = {"ticks": {"color": TEXTE_DOUX, "font": {"size": 13}},
                  "grid": {"color": GRILLE}, "border": {"display": False, "dash": [2, 4]}}
    if echelle:
        axe_valeur.update(echelle)
        axe_valeur.setdefault("ticks", {}).update({"color": TEXTE_DOUX, "font": {"size": 13}})
    if pourcent:
        axe_valeur["ticks"]["format"] = {"style": "percent", "maximumFractionDigits": 0}
    axe_cat = {"ticks": {"color": TEXTE, "font": {"size": 14}}, "grid": {"display": False},
               "border": {"color": "#888888"}}
    if titre_axe:
        axe_cat["title"] = {"display": True, "text": titre_axe, "color": TEXTE_DOUX, "font": {"size": 14}}
    plugins = {
        "legend": {"position": "top", "labels": {"color": TEXTE_DOUX, "usePointStyle": True,
                                                  "pointStyle": "circle", "font": {"size": 14}}},
        "title": {"display": True, "text": titre, "color": TEXTE, "align": "start",
                  "font": {"size": 20, "weight": "normal"}, "padding": {"bottom": 4}},
    }
    if sous_titre:
        plugins["subtitle"] = {"display": True, "text": sous_titre, "color": TEXTE_DOUX, "align": "start",
                               "font": {"size": 13}, "padding": {"bottom": 12}}
    opts = {"plugins": plugins, "layout": {"padding": {"top": 16, "right": 28, "left": 12, "bottom": 8}}}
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
    # Barres flottantes : un neutre reste visible sous forme de petit trait gris autour de zéro.
    donnees = [[0, s] if s != 0 else [-0.06, 0.06] for s in scores]
    return {"type": "bar", "data": {"labels": labels, "datasets": [{
        "data": donnees, "backgroundColor": [GRIS_BIAIS[s] for s in scores], "borderRadius": 2,
        "barPercentage": 0.7}]}, "options": opts}


def fmt(x):
    return f"{x:.1f}".replace(".", ",")


def normaliser_issues(info):
    """Accepte l'ancien format (hier/aujourdhui) et le nouveau (actuel/1j/1s/1m)."""
    issues = []
    for i in info.get("issues", []):
        d = {"issue": i.get("issue", "?")}
        d["actuel"] = i.get("actuel", i.get("aujourdhui"))
        d["1j"] = i.get("1j", i.get("hier"))
        d["1s"] = i.get("1s")
        d["1m"] = i.get("1m")
        if d["actuel"] is not None:
            issues.append(d)
    # Une cotation ancienne n'enregistre souvent qu'une issue : l'autre est le complément à 100 %.
    for per in ("actuel", "1j", "1s", "1m"):
        manquent = [d for d in issues if d[per] is None]
        connus = [d[per] for d in issues if d[per] is not None]
        if len(manquent) == 1 and connus and sum(connus) <= 100:
            manquent[0][per] = round(100 - sum(connus), 1)
    return issues


def graphe_taux(info):
    """Comme FedWatch : une colonne par issue, une barre par date (actuel, 1 j, 1 sem., 1 mois), en %."""
    issues = normaliser_issues(info)
    if not issues:
        return None
    periodes = [p for p in ("actuel", "1j", "1s", "1m") if any(i.get(p) is not None for i in issues)]
    if not periodes:
        return None
    dates = info.get("dates", {})
    natures = info.get("natures", {})
    datasets = []
    for p in periodes:
        detail = [x for x in (dates.get(p), "presse ≈" if natures.get(p) == "presse" else None) if x]
        nom = LIBELLES_TEMPS[p] + (f" ({', '.join(detail)})" if detail else "")
        datasets.append({"label": nom, "backgroundColor": BLEUS[p], "borderRadius": 2,
                         "categoryPercentage": 0.8, "barPercentage": 0.95,
                         "data": [None if i.get(p) is None else round(i[p] / 100, 4) for i in issues]})
    principale = max(issues, key=lambda i: i["actuel"])
    var = ""
    if principale.get("1j") is not None:
        ecart = principale["actuel"] - principale["1j"]
        var = f" · {'+' if ecart >= 0 else ''}{fmt(ecart)} pt sur 1 j"
    titre = f"Probabilités pour la réunion {info.get('banque', '?')} du {info.get('reunion', '?')}"
    sous = f"{principale['issue']} : {fmt(principale['actuel'])} %{var} · source : {info.get('source', '?')}"
    if "presse" in natures.values():
        sous += " · barres « presse » : valeurs tirées d'articles, approximatives"
    opts = options_base(titre, sous, echelle={"min": 0, "max": 1}, pourcent=True,
                        titre_axe=info.get("titre_axe", "Issue de la réunion"))
    return {"type": "bar", "data": {"labels": [i["issue"] for i in issues], "datasets": datasets},
            "options": opts}


def graphe_chemin(chemin_taux, date):
    lignes = [c for c in chemin_taux if c.get("maintenant") is not None]
    if not lignes:
        return None
    labels = [c["banque"] for c in lignes]
    avant = [c.get("il_y_a_7j") for c in lignes]
    maint = [c["maintenant"] for c in lignes]
    opts = options_base("Hausses (+) et baisses (-) de taux pricées sur 6 mois",
                        f"en points de base · {date}", titre_axe="Banque centrale")
    return {"type": "bar", "data": {"labels": labels, "datasets": [
        {"label": "Actuel", "data": maint, "backgroundColor": BLEUS["actuel"], "borderRadius": 2},
        {"label": "Il y a 7 jours", "data": avant, "backgroundColor": BLEUS["1s"], "borderRadius": 2},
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
        couleurs.append(FONCE if extreme else GRIS)
    m = max(5, -(-max(abs(v) for v in vals) * 1.15 // 5) * 5)  # arrondi au multiple de 5 supérieur
    opts = options_base(f"Positionnement spéculatif · CFTC du {date}",
                        "position nette des leveraged funds en % de l'intérêt ouvert · rouge foncé = extrême sur 3 ans",
                        horizontal=True, echelle={"min": -m, "max": m})
    opts["plugins"]["legend"] = {"display": False}
    return {"type": "bar", "data": {"labels": labels, "datasets": [{
        "data": vals, "backgroundColor": couleurs, "borderRadius": 2}]}, "options": opts}


def graphe_performance(lignes, semaine):
    lignes = [l for l in lignes if l.get("variation") not in (None, "")]
    if not lignes:
        return None
    labels, vals, couleurs = [], [], []
    for l in lignes:
        b = l.get("biais_debut")
        try:
            s = int(b)
            couleur, nom = GRIS_BIAIS[s], NIVEAUX[s]
        except (TypeError, ValueError, KeyError):
            couleur, nom = GRIS, "biais inconnu"
        labels.append(f"{l['devise']} · {nom}")
        vals.append(float(l["variation"]))
        couleurs.append(couleur)
    m = max(0.5, -(-max(abs(v) for v in vals) * 1.2 // 0.5) * 0.5)  # arrondi au demi-point supérieur
    opts = options_base(f"Biais et résultat · semaine {semaine}",
                        "variation face aux 7 autres devises (taux BCE) · couleur = biais du début de semaine",
                        horizontal=True, echelle={"min": -m, "max": m})
    opts["plugins"]["legend"] = {"display": False}
    return {"type": "bar", "data": {"labels": labels, "datasets": [{
        "data": vals, "backgroundColor": couleurs, "borderRadius": 2}]}, "options": opts}


def graphe_valeur(l):
    """Cours (noir) contre juste valeur de court terme (gris, pointillé) et sa bande de ±1,5 écart-type."""
    serie = l.get("serie") or {}
    if not serie.get("dates"):
        return None
    labels = [d[8:10] + "/" + d[5:7] for d in serie["dates"]]
    fiab = "" if l.get("fiable") else " · MODÈLE PEU FIABLE"
    titre = f"{l['paire']} : cours contre juste valeur de court terme"
    sous = (f"écart {'+' if l['ecart_pct'] >= 0 else ''}{fmt(l['ecart_pct'])} % (z {'+' if l['z'] >= 0 else ''}{fmt(l['z'])}) · "
            f"moteurs : {l.get('facteurs', '?')} · ils expliquent {round(l['r2'] * 100)} % des mouvements · "
            f"{l.get('jours', '?')} jours{fiab}")
    opts = options_base(titre, sous)
    opts["plugins"]["subtitle"]["text"] = [sous, "trait noir = cours · pointillé = juste valeur · zone grise = ±1,5 écart-type"]
    opts["plugins"]["legend"] = {"display": False}
    opts["elements"] = {"point": {"radius": 0}, "line": {"tension": 0.15}}
    opts["scales"]["x"]["ticks"].update({"maxTicksLimit": 8, "maxRotation": 0})
    opts["scales"]["y"] = {"ticks": {"color": TEXTE_DOUX, "font": {"size": 13}},
                           "grid": {"color": GRILLE}, "border": {"display": False}}
    return {"type": "line", "data": {"labels": labels, "datasets": [
        {"label": "Bande ±1,5 écart-type", "data": serie["haut"], "borderColor": "rgba(0,0,0,0)",
         "backgroundColor": "rgba(0,0,0,0.06)", "fill": "+1", "pointRadius": 0},
        {"label": "_bas", "data": serie["bas"], "borderColor": "rgba(0,0,0,0)", "fill": False, "pointRadius": 0},
        {"label": "Juste valeur", "data": serie["juste"], "borderColor": "#8a8a8a", "borderDash": [6, 4],
         "borderWidth": 2, "fill": False},
        {"label": "Cours", "data": serie["cours"], "borderColor": FONCE, "borderWidth": 2.5, "fill": False},
    ]}, "options": opts}


def lire_valeur():
    """Résultat de scripts/valeur.py de moins de 4 jours, sinon rien."""
    v = lire_json(os.path.join("donnees", "valeur.json"), None)
    if not v or not v.get("date"):
        return {}
    try:
        if (maintenant_paris().date() - dt.date.fromisoformat(v["date"])).days > 4:
            return {}
    except ValueError:
        return {}
    return {l["devise"]: l for l in v.get("lignes", []) if l.get("statut") == "ok"}


def ligne_valeur(dev, valeurs):
    def sg(x):
        return ("+" if x >= 0 else "") + fmt(x)
    if dev == "USD":
        morceaux = [f"{d} {sg(-l['z'])}" for d, l in valeurs.items() if l.get("fiable")]
        if not morceaux:
            return ""
        return ("dollar face à chaque devise, en écarts-types (négatif = dollar moins cher que ses moteurs) : "
                + " · ".join(morceaux))
    l = valeurs.get(dev)
    if not l:
        return ""
    lien = ""
    if l.get("corr_ecart_taux_20j") is not None:
        lien = f" · lien avec l'écart de taux sur 20 j : {fmt(l['corr_ecart_taux_20j'])}"
    return (f"{l['paire']} {str(l['cours']).replace('.', ',')} contre juste valeur {str(l['juste_valeur']).replace('.', ',')} "
            f"({sg(l['ecart_pct'])} %, z {sg(l['z'])}) · {l['lecture']} · écart de taux {sg(l['var_spread_20j_pb'])} pb "
            f"et cours {sg(l['var_cours_20j_pct'])} % sur 20 j{lien}")


def barre_texte(valeur, maximum, largeur=20):
    if maximum <= 0:
        return "░" * largeur
    plein = max(0, min(largeur, round(abs(valeur) / maximum * largeur)))
    return "█" * plein + "░" * (largeur - plein)


def secours_taux(info):
    lignes = [f"{info.get('banque', '?')} · réunion du {info.get('reunion', '?')}"]
    for i in normaliser_issues(info):
        autres = " · ".join(f"{LIBELLES_TEMPS[p]} {fmt(i[p])}" for p in ("1j", "1s", "1m") if i.get(p) is not None)
        lignes.append(f"{i['issue'][:14]:<14} {barre_texte(i['actuel'], 100)} {fmt(i['actuel'])} %"
                      + (f" ({autres})" if autres else ""))
    return "\n".join(lignes)


def image(nom, config, secours_texte=None):
    """Renvoie (fichiers, texte_de_secours)."""
    if config is None:
        return [], ""
    png = quickchart(config)
    if png:
        return [(nom, png)], ""
    return [], (f"\n```\n{secours_texte}\n```" if secours_texte else "")


# ---------------------------------------------------------------- messages des devises

POIDS = {"fort": 3, "moyen": 2, "faible": 1}
SEUIL_PRICE = 90  # en dessous, un événement n'est pas « déjà dans les prix » : il reste quelque chose à jouer
SEUIL_SOLDE = 3  # écart de poids à partir duquel le court terme fait bouger le biais d'un cran
MOTS_INTERDITS = ("selon ", "d'après ")
# Ce qui peut faire bouger une devise. Un avis d'analyste n'est jamais un point haussier ou
# baissier : il va dans les avis, ou dans « compte peu » avec la raison « opinion seule ».
TYPES_FAITS = {"banque_centrale", "donnee", "prix_marche", "positionnement", "politique",
               "matieres_premieres", "risque", "flux", "valorisation"}
FENETRE_PASSE, FENETRE_FUTUR = 7, 14  # jours : un point fort ou moyen agit dans cette fenêtre
CIBLE_MESSAGE = 1900  # marge sous la limite de 2000 caractères de Discord


def maintenant_paris():
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo("Europe/Paris"))
    except Exception:  # pas de base de fuseaux : on approxime avec l'heure d'hiver
        return dt.datetime.now(dt.timezone(dt.timedelta(hours=1)))


def txt(x):
    return str(x or "").strip()


def lien_source(p):
    nom, lien = txt(p.get("source")), txt(p.get("lien"))
    if lien.startswith("http"):
        return f"[{nom or 'source'}](<{lien}>)"
    return nom


def date_courte(x):
    try:
        return dt.date.fromisoformat(txt(x)[:10]).strftime("%d/%m")
    except ValueError:
        return ""


def nb_lignes(texte):
    return f"> {texte}"


def bloc_point(n, p):
    """Un point développé : titre, puis le fait, pourquoi ça pousse, ce qui est pricé, ce qui reste."""
    poids = txt(p.get("poids")).lower()
    tete = f"**{n}. {txt(p.get('titre')) or txt(p.get('point'))}** · {poids.capitalize()}"
    if date_courte(p.get("quand")):
        tete += f" · 📅 {date_courte(p.get('quand'))}"
    lignes = [tete]
    src = lien_source(p)
    fait = txt(p.get("fait")) or txt(p.get("point"))
    lignes.append(nb_lignes(f"**Fait :** {fait}" + (f" · {src}" if src else "")))
    if txt(p.get("mecanisme")):
        lignes.append(nb_lignes(f"**Pourquoi ça pousse :** {txt(p.get('mecanisme'))}"))
    if txt(p.get("deja_price")):
        lignes.append(nb_lignes(f"**Déjà dans les prix :** {txt(p.get('deja_price'))}"))
    if txt(p.get("reste")):
        lignes.append(nb_lignes(f"**Ce qui reste à jouer :** {txt(p.get('reste'))}"))
    return "\n".join(lignes)


def puce_neutre(p):
    s = f"• **{txt(p.get('titre')) or txt(p.get('point'))}** → *{txt(p.get('pourquoi'))}*"
    src = lien_source(p)
    return s + (f" · {src}" if src else "")


def bloc_driver(n, d):
    lignes = [f"**{n}. {txt(d.get('nom'))}** · lien {txt(d.get('force'))}"
              + (f" · depuis le {txt(d.get('depuis'))}" if txt(d.get("depuis")) else "")]
    src = lien_source(d)
    lignes.append(nb_lignes(f"**Preuve :** {txt(d.get('preuve'))}" + (f" · {src}" if src else "")))
    lignes.append(nb_lignes(f"**Pourquoi il domine :** {txt(d.get('pourquoi'))}"))
    return "\n".join(lignes)


def total_plafonne(points):
    """Somme des poids, plafonnée à 3 par canal : plusieurs faits qui agissent par le même canal
    (par exemple trois données qui renforcent la même hausse de la BoJ) ne comptent pas plus
    qu'un fait fort. Évite de compter trois fois la même idée."""
    par_canal = {}
    for p in points or []:
        canal = cle_texte(p.get("canal")) or cle_texte(p.get("titre")) or cle_texte(p.get("point"))
        par_canal[canal] = par_canal.get(canal, 0) + POIDS.get(txt(p.get("poids")).lower(), 0)
    return sum(min(3, v) for v in par_canal.values())


def solde_points(bloc):
    """Barème (convention personnelle) : fort 3, moyen 2, faible 1, plafond 3 par canal ;
    solde = hausse - baisse."""
    h = total_plafonne(bloc.get("haussiers"))
    b = total_plafonne(bloc.get("baissiers"))
    solde = h - b
    penche = 1 if solde >= SEUIL_SOLDE else (-1 if solde <= -SEUIL_SOLDE else 0)
    return h, b, penche


def niveau_attendu(bloc):
    """Fond (score -3..3) décalé d'un cran au plus selon le solde des points de court terme."""
    try:
        fond = int(bloc.get("fond_score"))
    except (TypeError, ValueError):
        return None
    _, _, penche = solde_points(bloc)
    return max(-3, min(3, fond + penche))


def tri_points(liste):
    return sorted(liste or [], key=lambda p: -POIDS.get(txt(p.get("poids")).lower(), 0))


def est_structure(bloc):
    return isinstance(bloc, dict) and "haussiers" in bloc


def empaqueter(sections):
    """Regroupe des sections en messages de moins de CIBLE_MESSAGE caractères."""
    messages, courant = [], ""
    for sec in sections:
        sec = sec.strip()
        if not sec:
            continue
        if courant and len(courant) + 2 + len(sec) > CIBLE_MESSAGE:
            messages.append(courant)
            courant = ""
        courant = f"{courant}\n\n{sec}" if courant else sec
    if courant:
        messages.append(courant)
    return messages


def composer_devise(dev, bloc, horo, statut):
    """Renvoie trois groupes de messages : l'analyse, les taux (avec le graphique), la suite."""
    if not est_structure(bloc):
        return [txt(bloc.get("texte"))], [], []
    niveau = txt(bloc.get("niveau"))
    score = SCORE_PAR_NOM.get(niveau.lower(), 0)
    tete = [f"{PASTILLES.get(score, '⚪')} **{dev} · {niveau}** · depuis le {txt(bloc.get('depuis'))}",
            f"-# Mis à jour {horo}" + (f" · {statut}" if statut else ""),
            f"**En bref :** {txt(bloc.get('resume'))}",
            f"**Fond (1-3 mois) :** {txt(bloc.get('fond'))}"]
    for cle, nom in (("reaction", "Réaction du marché"), ("changement", "Changé"), ("nouveau", "Nouveau")):
        if txt(bloc.get(cle)):
            tete.append(f"**{nom} :** {txt(bloc.get(cle))}")
    sections = ["\n".join(tete)]
    drivers = bloc.get("drivers") or []
    if drivers:
        sections.append("🧭 **Ce qui fait bouger la devise en ce moment**")
        sections += [bloc_driver(i, d) for i, d in enumerate(drivers, 1)]
    elif txt(bloc.get("moteur")):
        sections.append(f"🧭 **Moteur du moment :** {txt(bloc.get('moteur'))}")
    sections.append("🟢 **Ce qui pousse à la hausse**")
    sections += [bloc_point(i, p) for i, p in enumerate(tri_points(bloc.get("haussiers")), 1)]
    sections.append("🔴 **Ce qui pousse à la baisse**")
    sections += [bloc_point(i, p) for i, p in enumerate(tri_points(bloc.get("baissiers")), 1)]
    sections.append("\n".join(["⚪ **Ce qui compte peu, et pourquoi**"]
                              + [puce_neutre(p) for p in bloc.get("neutres") or []]))
    ph, pb_, penche = solde_points(bloc)
    sens = {1: "penche à la hausse (+1)", -1: "penche à la baisse (-1)", 0: "équilibré (0)"}[penche]
    try:
        fond_s = int(bloc.get("fond_score"))
        fond_txt = f"{NIVEAUX.get(fond_s, '?').lower()} ({fond_s:+d})".replace("(+0)", "(0)")
    except (TypeError, ValueError):
        fond_txt = "?"
    pq = [f"⚖️ **Pourquoi « {niveau} »**",
          f"• **Calcul :** fond {fond_txt} · points hausse {ph} contre baisse {pb_} (fort 3, moyen 2, faible 1, plafond 3 par canal) "
          f"→ court terme {sens} → **{niveau}**"]
    if txt(bloc.get("maintien")):
        pq.append(f"• **Maintenu malgré le calcul :** {txt(bloc.get('maintien'))}")
    pq += [f"• **Pas plus haut :** {txt(bloc.get('pas_plus_haut'))}",
           f"• **Pas plus bas :** {txt(bloc.get('pas_plus_bas'))}"]
    sections.append("\n".join(pq))
    # On garde un titre de section avec son premier point : on colle les titres seuls au bloc suivant.
    fusion = []
    for sec in sections:
        if fusion and fusion[-1].endswith("**") and "\n" not in fusion[-1] and fusion[-1].startswith(("🧭", "🟢", "🔴")):
            fusion[-1] += "\n" + sec
        else:
            fusion.append(sec)
    analyse = empaqueter(fusion)

    taux = []
    if txt(bloc.get("taux_ligne")):
        taux = [f"📊 **{dev} · Taux :** {txt(bloc.get('taux_ligne'))}"]

    suite = []
    if txt(bloc.get("a_venir")):
        suite.append(f"📅 **À venir :** {txt(bloc.get('a_venir'))}")
    obj = ["❓ **Si on te dit…**"]
    for o in bloc.get("objections") or []:
        src = lien_source(o)
        obj.append(f"> « {txt(o.get('question'))} »\n→ {txt(o.get('reponse'))}" + (f" · {src}" if src else ""))
    pied = f"-# Vérification incomplète : {txt(bloc.get('verification'))}" if txt(bloc.get("verification")) else ""
    return analyse, taux, empaqueter(["\n".join(suite), "\n".join(obj), pied])


def date_valide(x):
    try:
        d = dt.date.fromisoformat(txt(x)[:10])
    except ValueError:
        return False
    return d <= maintenant_paris().date() + dt.timedelta(days=1)


def verifier_devise(dev, bloc):
    """Contrôle les messages structurés : rien de vide, chaque point est un fait sourcé, daté,
    expliqué, et le biais suit le calcul (ou la raison du maintien est écrite)."""
    pb = []
    if not est_structure(bloc):
        return pb
    if txt(bloc.get("niveau")).lower() not in SCORE_PAR_NOM:
        pb.append(f"{dev} : « niveau » doit être un des 7 degrés de l'échelle")
    for cle in ("depuis", "resume", "fond", "pas_plus_haut", "pas_plus_bas"):
        if not txt(bloc.get(cle)):
            pb.append(f"{dev} : champ « {cle} » vide")
    try:
        if not -3 <= int(bloc.get("fond_score")) <= 3:
            raise ValueError
    except (TypeError, ValueError):
        pb.append(f"{dev} : « fond_score » doit être un entier de -3 à 3 (le score du fond dans etat.json)")
    drivers = bloc.get("drivers") or []
    if not drivers:
        pb.append(f"{dev} : « drivers » vide : dis ce qui fait bouger la devise en ce moment, avec la preuve")
    for i, d in enumerate(drivers, 1):
        manque = [k for k in ("nom", "force", "preuve", "pourquoi", "source") if not txt(d.get(k))]
        if manque:
            pb.append(f"{dev}, driver {i} : il manque {', '.join(manque)}")
        if txt(d.get("force")) and txt(d.get("force")).lower() not in POIDS:
            pb.append(f"{dev}, driver {i} : force « {d.get('force')} » (fort, moyen ou faible)")
    for cat in ("haussiers", "baissiers", "neutres"):
        liste = bloc.get(cat) or []
        if not liste and cat != "neutres":
            pb.append(f"{dev} : aucun point dans « {cat} » (il y en a toujours au moins un : cherche-le)")
        for i, p in enumerate(liste, 1):
            if cat == "neutres":
                requis = ["source", "date", "type", "pourquoi"]
                if not (txt(p.get("titre")) or txt(p.get("point"))):
                    requis.append("titre")
            else:
                requis = ["titre", "fait", "mecanisme", "canal", "source", "date", "type", "poids", "quand"]
                if txt(p.get("poids")).lower() in ("fort", "moyen"):
                    requis += ["deja_price", "reste"]
            manque = [k for k in requis if not txt(p.get(k))]
            if manque:
                pb.append(f"{dev}, {cat} {i} : il manque {', '.join(manque)}")
            if cat == "neutres":
                pq = txt(p.get("pourquoi")).lower()
                if "prix" in pq or "pricé" in pq:
                    pcts = [float(x.replace(",", ".")) for x in re.findall(r"(\d+(?:[.,]\d+)?)\s*%", pq)]
                    if pcts and max(pcts) < SEUIL_PRICE:
                        pb.append(f"{dev}, neutres {i} : « déjà dans les prix » à {max(pcts):g} % seulement : il reste "
                                  f"{100 - max(pcts):g} % à jouer, plus ce que les données d'ici là peuvent changer. "
                                  f"Fais-en un point haussier ou baissier avec « ce qui reste à jouer »")
                continue
            texte = (txt(p.get("titre")) + " " + txt(p.get("fait"))).lower()
            mot = next((m for m in MOTS_INTERDITS if m in f" {texte}"), None)
            if mot:
                pb.append(f"{dev}, {cat} {i} : « {mot.strip()} » : écris le fait lui-même (chiffre, date, "
                          f"décision), pas ce qu'une organisation en pense")
            typ = txt(p.get("type")).lower()
            if typ and typ not in TYPES_FAITS:
                pb.append(f"{dev}, {cat} {i} : type « {typ} » interdit ici. Un avis d'analyste n'est pas un "
                          f"fait : mets-le dans « neutres » avec « opinion seule », ou sers-t'en pour une objection")
            if typ == "valorisation" and txt(p.get("poids")).lower() == "fort":
                pb.append(f"{dev}, {cat} {i} : un écart de valorisation ne peut pas être « fort » à lui seul")
            if txt(p.get("poids")) and txt(p.get("poids")).lower() not in POIDS:
                pb.append(f"{dev}, {cat} {i} : poids « {p.get('poids')} » (fort, moyen ou faible)")
            if txt(p.get("poids")).lower() in ("fort", "moyen") and txt(p.get("quand")):
                try:
                    ecart = (dt.date.fromisoformat(txt(p.get("quand"))[:10]) - maintenant_paris().date()).days
                    if not -FENETRE_PASSE <= ecart <= FENETRE_FUTUR:
                        pb.append(f"{dev}, {cat} {i} : poids {p.get('poids')} mais « quand » ({p.get('quand')}) est hors "
                                  f"de la fenêtre de 7 jours passés à 14 jours à venir. Mets-le en poids faible, "
                                  f"ou dans « neutres » (déjà digéré ou trop lointain)")
                except ValueError:
                    pb.append(f"{dev}, {cat} {i} : « quand » illisible (AAAA-MM-JJ)")
        for i, p in enumerate(liste, 1):
            if txt(p.get("date")) and not date_valide(p.get("date")):
                pb.append(f"{dev}, {cat} {i} : date « {p.get('date')} » illisible ou future (AAAA-MM-JJ)")
    objs = bloc.get("objections") or []  # facultatives : non publiées, gardées dans arguments.csv
    for i, o in enumerate(objs, 1):
        manque = [k for k in ("question", "reponse", "source") if not txt(o.get(k))]
        if manque:
            pb.append(f"{dev}, objection {i} : il manque {', '.join(manque)}")
    attendu = niveau_attendu(bloc)
    reel = SCORE_PAR_NOM.get(txt(bloc.get("niveau")).lower())
    if attendu is not None and reel is not None and attendu != reel and not txt(bloc.get("maintien")):
        h, b, _ = solde_points(bloc)
        pb.append(f"{dev} : le calcul donne « {NIVEAUX[attendu]} » (fond {bloc.get('fond_score')}, points hausse {h} "
                  f"contre baisse {b}) mais le biais est « {bloc.get('niveau')} ». Corrige les poids ou le biais, "
                  f"ou écris dans « maintien » la règle de stabilité qui garde l'ancien biais")
    return pb


# ---------------------------------------------------------------- enregistrement des données

COLONNES_TAUX = ["date_releve", "banque", "reunion", "issue", "probabilite", "pb_6_mois", "source", "nature"]
COLONNES_ARGS = ["horodatage", "devise", "niveau", "categorie", "type", "canal", "quand", "poids", "point",
                 "fait", "mecanisme", "deja_price", "reste", "pourquoi", "source", "lien", "date_source"]
TOLERANCES = {"1j": (1, 1, 4), "1s": (7, 5, 9), "1m": (30, 25, 35)}  # cible, min, max (jours)
PRIORITE_NATURE = {"source": 0, "releve": 1, "presse": 2}


def cle_texte(x):
    return "".join(txt(x).lower().split())


def lire_csv(nom):
    try:
        with open(chemin(nom), newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        return []


def ecrire_csv(nom, colonnes, lignes):
    tmp = chemin(nom + ".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=colonnes, extrasaction="ignore")
        w.writeheader()
        for l in lignes:
            w.writerow({c: l.get(c, "") for c in colonnes})
    os.replace(tmp, chemin(nom))


def reunion_de(info):
    return txt(info.get("reunion_iso")) or txt(info.get("reunion"))


def date_cotation(info, aujourd_hui):
    """Date à laquelle la probabilité « actuelle » a été cotée (pas la date du passage)."""
    d = txt(info.get("date_cotation"))[:10]
    try:
        d = dt.date.fromisoformat(d)
        return d if d <= aujourd_hui else aujourd_hui
    except ValueError:
        return aujourd_hui


def completer_taux(info, historique, aujourd_hui):
    """Remplit 1 j, 1 sem. et 1 mois manquants avec le relevé le plus proche de taux.csv.
    Les écarts se comptent depuis la date de cotation de la valeur actuelle : une valeur
    recopiée d'un article de vendredi n'est jamais comparée à elle-même."""
    issues = info.get("issues") or []
    dates, natures = info.setdefault("dates", {}), info.setdefault("natures", {})
    reference = date_cotation(info, aujourd_hui)
    if reference != aujourd_hui:
        dates.setdefault("actuel", reference.strftime("%d/%m"))
    banque = cle_texte(info.get("banque"))
    reunions = {cle_texte(info.get("reunion_iso")), cle_texte(info.get("reunion"))} - {""}
    for periode, (cible, mini, maxi) in TOLERANCES.items():
        if all(i.get(periode) is not None for i in issues):
            continue
        candidats = {}
        for l in historique:
            if cle_texte(l.get("banque")) != banque or cle_texte(l.get("reunion")) not in reunions:
                continue
            try:
                d = dt.date.fromisoformat(txt(l.get("date_releve"))[:10])
                v = float(txt(l.get("probabilite")).replace(",", "."))
            except ValueError:
                continue
            ecart = (reference - d).days
            if not mini <= ecart <= maxi:
                continue
            rang = (abs(ecart - cible), PRIORITE_NATURE.get(txt(l.get("nature")) or "releve", 3))
            candidats.setdefault(d, []).append((rang, cle_texte(l.get("issue")), v, txt(l.get("nature")) or "releve"))
        if not candidats:
            continue
        # une seule date pour toute la période, la plus proche de la cible, la plus fiable
        meilleure = min(candidats, key=lambda d: min(c[0] for c in candidats[d]))
        par_issue = {}
        for rang, iss, v, nat in sorted(candidats[meilleure]):
            par_issue.setdefault(iss, (v, nat))
        rempli, presse = False, False
        for i in issues:
            if i.get(periode) is None and cle_texte(i.get("issue")) in par_issue:
                i[periode], nat = par_issue[cle_texte(i.get("issue"))]
                rempli, presse = True, presse or nat == "presse"
        if rempli:
            dates.setdefault(periode, meilleure.strftime("%d/%m"))
            if presse:
                natures[periode] = "presse"


def enregistrer(pub, etat):
    """Sauvegarde tout ce qui a été trouvé à ce passage. Appelé avant tout envoi."""
    now = maintenant_paris()
    jour, horo = now.date().isoformat(), now.strftime("%Y-%m-%d %H:%M")
    historique = lire_csv("taux.csv")
    for l in historique:
        extra = l.pop(None, None)  # ligne ajoutée avec la colonne « nature » sous l'ancien en-tête
        if extra and not txt(l.get("nature")):
            l["nature"] = txt(extra[0])
        if txt(l.get("nature")) not in PRIORITE_NATURE:
            l["nature"] = "releve"
    index = {(l["date_releve"][:10], cle_texte(l["banque"]), cle_texte(l["reunion"]), cle_texte(l["issue"])): l
             for l in historique}
    n_taux = n_args = 0
    devises = pub.get("devises") or {}
    for dev in DEVISES:
        bloc = devises.get(dev) or {}
        info = bloc.get("taux")
        if info:
            dates_iso = info.get("dates_iso") or {}
            for i in info.get("issues") or []:
                for periode in ("actuel", "1j", "1s", "1m"):
                    v = i.get(periode)
                    if v is None:
                        continue
                    if periode == "actuel":
                        d, nature = date_cotation(info, now.date()).isoformat(), "releve"
                    elif dates_iso.get(periode) and date_valide(dates_iso[periode]):
                        d, nature = txt(dates_iso[periode])[:10], "source"
                    else:
                        continue
                    k = (d, cle_texte(info.get("banque")), cle_texte(reunion_de(info)), cle_texte(i.get("issue")))
                    if nature == "source" and k in index and index[k].get("nature") == "releve":
                        continue  # on ne remplace pas un relevé du jour par une valeur passée
                    index[k] = {"date_releve": d, "banque": txt(info.get("banque")), "reunion": reunion_de(info),
                                "issue": txt(i.get("issue")), "probabilite": v,
                                "pb_6_mois": info.get("pb_6_mois", ""), "source": txt(info.get("source")),
                                "nature": nature}
                    n_taux += 1
            completer_taux(info, list(index.values()), now.date())
        if est_structure(bloc):
            lignes = []
            for cat, cle in (("haussier", "haussiers"), ("baissier", "baissiers"), ("neutre", "neutres")):
                for p in bloc.get(cle) or []:
                    lignes.append({"horodatage": horo, "devise": dev, "niveau": txt(bloc.get("niveau")),
                                   "categorie": cat, "type": txt(p.get("type")), "quand": txt(p.get("quand")),
                                   "canal": txt(p.get("canal")),
                                   "poids": txt(p.get("poids")), "point": txt(p.get("titre")) or txt(p.get("point")),
                                   "fait": txt(p.get("fait")), "mecanisme": txt(p.get("mecanisme")),
                                   "deja_price": txt(p.get("deja_price")), "reste": txt(p.get("reste")),
                                   "pourquoi": txt(p.get("pourquoi")), "source": txt(p.get("source")),
                                   "lien": txt(p.get("lien")), "date_source": txt(p.get("date"))})
            for d in bloc.get("drivers") or []:
                lignes.append({"horodatage": horo, "devise": dev, "niveau": txt(bloc.get("niveau")),
                               "categorie": "driver", "poids": txt(d.get("force")), "point": txt(d.get("nom")),
                               "fait": txt(d.get("preuve")), "mecanisme": txt(d.get("pourquoi")),
                               "source": txt(d.get("source")), "lien": txt(d.get("lien"))})
            for o in bloc.get("objections") or []:
                lignes.append({"horodatage": horo, "devise": dev, "niveau": txt(bloc.get("niveau")),
                               "categorie": "objection", "point": txt(o.get("question")),
                               "pourquoi": txt(o.get("reponse")), "source": txt(o.get("source")),
                               "lien": txt(o.get("lien"))})
            n_args += len(lignes)
            if not SIMULATION:
                existe = os.path.exists(chemin("arguments.csv"))
                if existe:
                    with open(chemin("arguments.csv"), newline="", encoding="utf-8") as f:
                        entete = next(csv.reader(f), [])
                    if entete != COLONNES_ARGS:  # ancien en-tête : on réécrit avec les nouvelles colonnes
                        ecrire_csv("arguments.csv", COLONNES_ARGS, lire_csv("arguments.csv"))
                with open(chemin("arguments.csv"), "a", newline="", encoding="utf-8") as f:
                    w = csv.DictWriter(f, fieldnames=COLONNES_ARGS, extrasaction="ignore")
                    if not existe:
                        w.writeheader()
                    w.writerows(lignes)
    if SIMULATION:
        noter(f"[simulation] à enregistrer : {n_taux} probabilité(s), {n_args} point(s) d'argument")
        return
    lignes_taux = sorted(index.values(), key=lambda l: (l["date_releve"], l["banque"], l["reunion"], l["issue"]))
    ecrire_csv("taux.csv", COLONNES_TAUX, lignes_taux)
    dossier = chemin("releves", now.strftime("%Y"), now.strftime("%m"))
    os.makedirs(dossier, exist_ok=True)
    with open(os.path.join(dossier, now.strftime("%Y-%m-%d_%H%M") + ".json"), "w", encoding="utf-8") as f:
        json.dump(pub, f, ensure_ascii=False, indent=1)
    etat["dernier_enregistrement"] = horo
    noter(f"enregistré : {n_taux} probabilité(s) dans taux.csv, {n_args} point(s) dans arguments.csv, "
          f"copie complète dans releves/")


BANQUE_DEVISE = {"fed": "USD", "bce": "EUR", "ecb": "EUR", "boe": "GBP", "boj": "JPY", "bns": "CHF", "snb": "CHF",
                 "boc": "CAD", "rba": "AUD", "rbnz": "NZD"}


def charger_diapos():
    """Le module des diapos, ou None (retour aux messages texte) si matplotlib manque."""
    try:
        import diapos
        return diapos
    except Exception as e:  # ImportError ou police introuvable
        noter(f"attention : diapos indisponibles ({e}) : messages texte à la place. "
              f"Installe matplotlib : python -m pip install --quiet matplotlib")
        return None


# ---------------------------------------------------------------- publication

def publier_permanent(etat, salon, textes, mention, images, erreurs, morts, index_images=0):
    """Publie un ou plusieurs messages, garde leurs identifiants, puis supprime les anciens.

    La mention éventuelle n'est mise que sur le premier message ; les images vont sur le
    message numéro `index_images`."""
    if isinstance(textes, str):
        textes = [textes]
    # Chaque élément est un texte, ou un couple (texte, images) quand ce message porte ses images.
    paires = [(t, None) if isinstance(t, str) else (t[0], t[1]) for t in textes]
    if any(im is not None for _, im in paires):
        images = None
    paires = [(t, im) for t, im in paires if t and t.strip()]
    textes = [t for t, _ in paires]
    if not textes:
        return
    ids = etat.setdefault("messages_discord", {})
    if salon in morts:
        return
    nouveaux = []
    for n, (texte, propres) in enumerate(paires):
        if images is not None:
            propres = images if n == min(index_images, len(textes) - 1) else None
        try:
            nouveaux.append(envoyer(salon, texte, mention and n == 0, propres or None))
        except SalonNonConfigure as e:
            IGNORES.append(f"#{salon.lower()}")
            noter(f"ignoré #{salon.lower()} : {e}")
            return
        except WebhookMort as e:
            morts.add(salon)
            erreurs.append(str(e))
            noter(f"ÉCHEC #{salon.lower()} : {e}")
            break
        except EchecEnvoi as e:
            erreurs.append(f"#{salon.lower()} : {e}")
            noter(f"ÉCHEC #{salon.lower()} : {e}")
            break
    if not nouveaux:
        return
    anciens = ids.get(salon)
    anciens = anciens if isinstance(anciens, list) else ([anciens] if anciens else [])
    complet = len(nouveaux) == len(textes)
    # Envoi partiel : on garde aussi les anciens messages pour ne rien perdre.
    ids[salon] = nouveaux if (complet or not SUPPRIMER_ANCIENS) else nouveaux + anciens
    if not SIMULATION:
        ecrire_json("etat.json", etat)  # on garde les identifiants tout de suite
    if complet and SUPPRIMER_ANCIENS:
        for ancien in anciens:
            supprimer(salon, ancien)
    noter(f"ok #{salon.lower()} ({len(nouveaux)} message(s))" if complet
          else f"PARTIEL #{salon.lower()} : {len(nouveaux)}/{len(textes)} message(s)")


SEUIL_PANIER = 4      # somme des 8 biais au-delà de laquelle le panier ne s'équilibre plus
ECART_COURS_MAX = 1.5  # % : écart toléré entre un cours cité et le fixing BCE du calcul de valorisation


def pcts_de(texte):
    return [float(x.replace(",", ".")) for x in re.findall(r"(\d+(?:[.,]\d+)?)\s*%", txt(texte))]


def textes_bloc(bloc):
    """Tous les textes d'un bloc devise, avec l'endroit d'où ils viennent."""
    out = [(k, txt(bloc.get(k))) for k in ("resume", "reaction", "nouveau", "fond", "pas_plus_haut",
                                           "pas_plus_bas", "maintien")]
    for cat in ("haussiers", "baissiers", "neutres"):
        for i, p in enumerate(bloc.get(cat) or [], 1):
            out.append((f"{cat} {i}", " ".join(txt(p.get(k)) for k in ("titre", "point", "fait", "deja_price",
                                                                        "reste", "pourquoi"))))
    return [(o, t) for o, t in out if t]


def positions_cftc():
    """Dernière position nette des fonds (% de l'intérêt ouvert) par devise, d'après positionnement.csv."""
    der = {}
    for l in lire_csv("positionnement.csv"):
        try:
            v = float(l["net_pct_oi"])
        except (KeyError, ValueError):
            continue
        if l.get("devise") and txt(l.get("date")) >= txt(der.get(l["devise"], ("", 0))[0]):
            der[l["devise"]] = (txt(l.get("date")), v)
    return {d: v for d, (_, v) in der.items()}


def verifier_coherence(pub, valeurs):
    """Contrôles entre les pages : ce qui est vrai pour une devise doit l'être pour les autres."""
    pb = []
    devs = pub.get("devises") or {}
    # a. Le panier. Un biais mesure une devise face aux 7 autres : sur les 8 devises, les biais
    # se compensent par construction. Si presque toutes baissent, une autre monte.
    niveaux = {d: SCORE_PAR_NOM.get(txt(b.get("niveau")).lower()) for d, b in devs.items() if isinstance(b, dict)}
    niveaux = {d: n for d, n in niveaux.items() if n is not None}
    if len(niveaux) == len(DEVISES):
        somme = sum(niveaux.values())
        if abs(somme) >= SEUIL_PANIER and not txt((pub.get("tableau") or {}).get("coherence_panier")):
            sens = "baissières" if somme < 0 else "haussières"
            pb.append(f"Panier : la somme des 8 biais vaut {somme:+d}. Un biais se mesure face aux 7 autres "
                      f"devises, donc les biais se compensent : trop de devises sont {sens} en même temps. "
                      f"Cherche la devise qui profite de ce que les autres subissent (souvent l'USD, quand le point "
                      f"« la Fed monte » est baissier ailleurs) et revois son biais, ou écris dans "
                      f"tableau.coherence_panier pourquoi le déséquilibre est voulu")
    # b. Un même fait a les mêmes chiffres partout : la probabilité de la Fed vient du bloc USD.
    usd = devs.get("USD") or {}
    ref = None
    for i in (usd.get("taux") or {}).get("issues") or []:
        if "statu" not in txt(i.get("issue")).lower() and i.get("actuel") is not None:
            ref = float(i["actuel"])
    if ref is not None:
        for dev, b in devs.items():
            if not isinstance(b, dict):
                continue
            for cat in ("haussiers", "baissiers"):
                for n, p in enumerate(b.get(cat) or [], 1):
                    if not re.search(r"\bFed\b|FOMC", txt(p.get("titre")) + " " + txt(p.get("canal"))):
                        continue
                    pcts = pcts_de(p.get("deja_price")) or pcts_de(p.get("fait"))
                    if pcts and abs(pcts[0] - ref) > 2:
                        pb.append(f"{dev}, {cat} {n} : la Fed y est pricée à {pcts[0]:g} % mais le bloc USD dit "
                                  f"{ref:g} % ({txt((usd.get('taux') or {}).get('date_cotation')) or 'cotation du jour'}). "
                                  f"Reprends le dernier chiffre, le même sur toutes les pages")
    # c. Valorisation : seulement avec un calcul du jour (valeur.py, moins de 4 jours).
    motif_z = re.compile(r"juste valeur|\bz\s*[=:]?\s*[-+−]?\d")
    for dev, b in devs.items():
        if not isinstance(b, dict) or dev in valeurs or dev == "USD":
            continue
        for ou, t in textes_bloc(b):
            if motif_z.search(t.lower()):
                pb.append(f"{dev}, {ou} : cite une juste valeur ou un z, mais le calcul de valorisation de {dev} "
                          f"n'est pas disponible aujourd'hui (source de taux en panne ou calcul de plus de 4 jours). "
                          f"Un ancien chiffre ne compte pas : retire-le")
                break
    # d. Les cours cités doivent coller au fixing BCE du calcul de valorisation.
    for dev, l in valeurs.items():
        b = devs.get(dev)
        if not isinstance(b, dict) or not l.get("paire") or not l.get("cours"):
            continue
        cours = float(l["cours"])
        forme = r"\d{2,3}(?:[.,]\d+)?" if cours >= 10 else r"\d[.,]\d{3,5}"
        motif = re.compile(re.escape(l["paire"]) + r"[^0-9]{0,30}?(?:[+\-−]?\d+(?:[.,]\d+)?\s*%[^0-9]{0,20}?)?(" + forme + r")")
        for ou, t in textes_bloc(b):
            for m in motif.finditer(t):
                x = float(m.group(1).replace(",", "."))
                if abs(x / cours - 1) * 100 > ECART_COURS_MAX:
                    pb.append(f"{dev}, {ou} : {l['paire']} cité à {m.group(1)}, mais le fixing BCE du "
                              f"{l.get('date', '?')} donne {cours:g} ({(x / cours - 1) * 100:+.1f} %). Vérifie le "
                              f"cours à la source et corrige le chiffre faux")
    # e. « Vendeurs » et « acheteurs » suivent le signe de la position nette, pas son centile.
    pos = positions_cftc()
    for dev, b in devs.items():
        if not isinstance(b, dict) or dev not in pos:
            continue
        net = pos[dev]
        for ou, t in textes_bloc(b):
            for phrase in re.split(r"[.;:]\s", t.lower()):
                if "fonds" not in phrase:
                    continue
                if net > 0 and re.search(r"\bvendeu", phrase):
                    pb.append(f"{dev}, {ou} : les fonds sont dits vendeurs, mais leur position nette est acheteuse "
                              f"({net:+.1f} % de l'intérêt ouvert). Écris « position la plus basse depuis X » "
                              f"avec le centile, pas « vendeurs »")
                    break
                if net < 0 and re.search(r"\bacheteu", phrase):
                    pb.append(f"{dev}, {ou} : les fonds sont dits acheteurs, mais leur position nette est vendeuse "
                              f"({net:+.1f} % de l'intérêt ouvert). Décris le centile, pas « acheteurs »")
                    break
    return pb


def verifier_affirmations(pub):
    """Refuse de publier si une affirmation de marché n'a pas de source ET de date."""
    problemes = []
    blocs = [("global", pub.get("global"))] + [(d, (pub.get("devises") or {}).get(d)) for d in DEVISES]
    for nom, bloc in blocs:
        if not bloc:
            continue
        affs = bloc.get("affirmations")
        if not affs and est_structure(bloc):
            continue  # les points et objections, contrôlés par verifier_devise, tiennent lieu d'affirmations
        if not affs:
            problemes.append(f"{nom} : liste « affirmations » absente ou vide")
            continue
        for i, a in enumerate(affs, 1):
            manque = [k for k in ("texte", "source", "date") if not str(a.get(k, "")).strip()]
            if manque:
                problemes.append(f"{nom}, affirmation {i} : il manque {', '.join(manque)}")
    return problemes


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
    p.add_argument("--seulement", default="", help="salons à publier, séparés par des virgules (ex. TAUX)")
    args = p.parse_args()
    SIMULATION = args.simulation

    etat = lire_json("etat.json", {}) or {}
    if args.test:
        mode_test(etat)
        return

    pub = lire_json(args.source)
    if not pub:
        erreur(f"{args.source} est absent : Claude doit l'écrire avant de lancer ce script.")

    seulement = {x.strip().upper() for x in args.seulement.split(",") if x.strip()}
    problemes = [] if seulement else verifier_affirmations(pub)
    for dev in ([] if seulement else DEVISES):
        problemes += verifier_devise(dev, (pub.get("devises") or {}).get(dev))
    if not seulement:
        problemes += verifier_coherence(pub, lire_valeur())
    if problemes:
        print("PUBLICATION REFUSÉE : relecture incomplète. Corrige publication.json puis relance.")
        for p_ in problemes:
            print(f"- {p_}")
        sys.exit(3)

    # Les données sont enregistrées avant tout envoi : un échec Discord ne les fait pas perdre.
    enregistrer(pub, etat)
    if not SIMULATION:
        ecrire_json("etat.json", etat)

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
    def voulu(salon):
        return not seulement or salon in seulement

    a_envoyer = (list(etat.get("alertes_en_attente", [])) + list(pub.get("alertes", []))) if voulu("ALERTES") else []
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
    if voulu("ALERTES"):
        etat["alertes_en_attente"] = restantes

    # Les diapos (images) remplacent les messages texte quand matplotlib est installé.
    D = charger_diapos()
    statut = pub.get("statut_marche", "")
    valeurs = lire_valeur()

    def pngs(prefixe, liste):
        return [(f"{prefixe}_{i}.png", x) for i, x in enumerate(liste, 1) if x][:10]

    # Pré-calcul : la page A4 de chaque devise (publiée dans son salon et réunie en PDF dans #tableau).
    pages, images_taux = {}, []
    for dev in DEVISES:
        bloc = (pub.get("devises") or {}).get(dev)
        if not bloc:
            continue
        info = None
        if bloc.get("taux"):
            info = dict(bloc["taux"], issues=normaliser_issues(bloc["taux"]))
            png = D.graphe_taux(info) if D else None
            if png:
                images_taux.append((f"taux_{dev}.png", png))
        if D and est_structure(bloc):
            pages[dev] = D.page_devise(dev, bloc, horo, statut, NIVEAUX, solde_points(bloc), valeur=valeurs.get(dev),
                                       valeurs_toutes=valeurs if dev == "USD" else None, info_taux=info)

    # 2. Tableau
    tab = pub.get("tableau")
    if tab and voulu("TABLEAU"):
        if D:
            scores = {d: SCORE_PAR_NOM.get(str(v).lower(), v) if isinstance(v, str) else int(v)
                      for d, v in (tab.get("biais") or {}).items()}
            if tab.get("lignes"):
                imgs = D.diapo_tableau(tab["lignes"], horo, scores, NIVEAUX, txt(tab.get("fiabilite")))
            else:
                imgs = D.diapo_texte("Biais FX · horizon 7 à 14 jours", f"Mis à jour {horo}", tab.get("texte", ""),
                                     txt(tab.get("fiabilite"))) + [D.graphe_biais(scores, NIVEAUX)]
            perf = pub.get("performance")
            if perf and perf.get("lignes"):
                ls = [l for l in perf["lignes"] if l.get("variation") is not None]
                imgs.append(D.graphe_barres_h(f"Résultat de la semaine {perf.get('semaine', '')} · variation face aux "
                                              f"7 autres devises", [l["devise"] for l in ls],
                                              [l["variation"] for l in ls], " %"))
            fichiers = pngs("tableau", imgs)
            toutes = [p for dev in DEVISES for p in pages.get(dev, [])]
            if toutes:
                doc = D.pdf(toutes)
                if doc and len(doc) < 9_500_000:
                    fichiers.append((f"daily_FX_{maintenant_paris().strftime('%Y-%m-%d_%Hh%M')}.pdf", doc))
            texte = f"📋 **Biais FX** · mis à jour {horo}" + (" · daily complet en PDF" if toutes else "")
            publier_permanent(etat, "TABLEAU", texte, tab.get("mention", True), fichiers, erreurs, morts)
        else:
            fichiers, secours = image("biais.png", graphe_biais(tab.get("biais", {}), horo))
            texte = f"```\n{tab.get('texte', '').strip()}\n```" + secours
            publier_permanent(etat, "TABLEAU", texte, tab.get("mention", True), fichiers, erreurs, morts)

    # 2 bis. Thèmes globaux
    g = pub.get("global")
    if g and voulu("GLOBAL"):
        if D and g.get("themes"):
            imgs = D.diapo_themes(g["themes"], horo)
            publier_permanent(etat, "GLOBAL", f"🌐 **Thèmes du marché** · {horo}", g.get("mention", False),
                              pngs("global", imgs), erreurs, morts)
        else:
            publier_permanent(etat, "GLOBAL", g.get("texte", "").strip(), g.get("mention", False), [], erreurs, morts)

    # 3. Salons des devises : la page A4 du jour
    for dev in DEVISES:
        bloc = (pub.get("devises") or {}).get(dev)
        if not bloc or not voulu(dev):
            continue
        taux = bloc.get("taux")
        if dev in pages:
            niveau = txt(bloc.get("niveau"))
            entete = f"{PASTILLES.get(SCORE_PAR_NOM.get(niveau.lower(), 0), '⚪')} **{dev} · {niveau}** · daily du {horo}"
            if txt(bloc.get("changement")):
                entete += f"\n**Changement :** {txt(bloc.get('changement'))}"
            publier_permanent(etat, dev, entete, bloc.get("mention", False),
                              pngs(f"{dev}_daily", D.en_png(pages[dev])), erreurs, morts)
            continue
        # Secours texte
        fichiers_taux, secours = [], ""
        if taux:
            fichiers_taux, secours = image(f"taux_{dev}.png", graphe_taux(taux), secours_taux(taux))
        analyse, ligne_taux, suite = composer_devise(dev, bloc, horo, statut)
        messages = list(analyse)
        if ligne_taux:
            messages.append((ligne_taux[0] + secours, fichiers_taux))
        lv = ligne_valeur(dev, valeurs)
        if lv:
            f_val = image(f"valeur_{dev}.png", graphe_valeur(valeurs[dev]))[0] if dev in valeurs else []
            messages.append((f"📐 **{dev} · Valeur :** {lv}", f_val))
        messages += suite
        publier_permanent(etat, dev, messages, bloc.get("mention", False), None, erreurs, morts)

    # 4. Salons thématiques
    t = pub.get("taux")
    if t and voulu("TAUX"):
        if D:
            if t.get("lignes"):
                # Variation depuis la cotation précédente, calculée à partir des blocs des devises.
                for l in t["lignes"]:
                    if txt(l.get("variation_1j")) not in ("", "—", "-", "n.d."):
                        continue
                    dev = BANQUE_DEVISE.get(cle_texte(l.get("banque")))
                    info = ((pub.get("devises") or {}).get(dev) or {}).get("taux") or {}
                    issues = [i for i in info.get("issues") or [] if i.get("actuel") is not None]
                    if issues:
                        top = max(issues, key=lambda i: i["actuel"])
                        if top.get("1j") is not None:
                            l["variation_1j"] = (f"{top['actuel'] - top['1j']:+.0f} pts".replace("+0 pts", "0 pt")
                                                 + f" (depuis {info.get('dates', {}).get('1j', '?')})")
                        else:
                            l["variation_1j"] = "pas de cotation antérieure"
                imgs = D.diapo_table_simple(
                    "Banques centrales · anticipations de taux", f"Mis à jour {horo}",
                    ["Banque", "Réunion", "Issue la plus probable", "Probabilité", "Variation", "Pricé 6 mois", "Source"],
                    [[l.get("banque", ""), l.get("reunion", ""), l.get("issue", ""), l.get("probabilite", ""),
                      l.get("variation_1j", ""), l.get("price_6m", ""), l.get("source", "")] for l in t["lignes"]],
                    [1, 1.3, 2.6, 1.3, 1.2, 1.4, 2.4])
            else:
                imgs = D.diapo_texte("Banques centrales · anticipations de taux", f"Mis à jour {horo}", t.get("texte", ""))
            chemin_png = D.graphe_chemin(t.get("chemin", []))
            fichiers = pngs("taux", imgs + ([chemin_png] if chemin_png else []))
            fichiers = (fichiers + images_taux)[:10]
            publier_permanent(etat, "TAUX", f"📊 **Anticipations de taux** · {horo}", t.get("mention", False),
                              fichiers, erreurs, morts)
        else:
            f, _ = image("chemin_taux.png", graphe_chemin(t.get("chemin", []), horo))
            publier_permanent(etat, "TAUX", t.get("texte", "").strip(), t.get("mention", False), f, erreurs, morts)
    a = pub.get("agenda")
    if a and voulu("AGENDA"):
        if D and a.get("evenements"):
            imgs = D.diapo_table_simple(
                "Calendrier", f"Mis à jour {horo} · heure de Paris",
                ["Date et heure", "Devise", "Événement", "Attendu", "Précédent", "Enjeu"],
                [[e.get("quand", ""), e.get("devise", ""), e.get("evenement", ""), e.get("attendu", ""),
                  e.get("precedent", ""), e.get("enjeu", "")] for e in a["evenements"]],
                [1.9, 0.9, 3, 1.2, 1.2, 3.8], pied="Calendrier : Forex Factory · consensus au moment du passage")
            publier_permanent(etat, "AGENDA", f"📅 **Calendrier** · {horo}", a.get("mention", False),
                              pngs("agenda", imgs), erreurs, morts)
        else:
            publier_permanent(etat, "AGENDA", a.get("texte", "").strip(), a.get("mention", False), [], erreurs, morts)
    pos = pub.get("positionnement")
    if pos and voulu("POSITIONNEMENT"):
        lignes_pos = [l for l in pos.get("lignes", []) if l.get("net_pct_oi") is not None]
        if D and lignes_pos:
            imgs = D.diapo_table_simple(
                "Positionnement des fonds spéculatifs (CFTC)", f"Données du {pos.get('date', '?')}",
                ["Devise", "Position nette (% de l'intérêt ouvert)", "Sur 1 semaine", "Centile sur 3 ans"],
                [[l["devise"], f"{l['net_pct_oi']:+.1f} %".replace(".", ","),
                  "" if l.get("var_1sem") is None else f"{l['var_1sem']:+.1f} pt".replace(".", ","),
                  "" if l.get("centile_3ans") is None else str(l["centile_3ans"])] for l in lignes_pos],
                [1, 3, 2, 2], pied="Source : CFTC, Traders in Financial Futures (leveraged funds)")
            imgs.append(D.graphe_barres_h("Position nette des fonds, en % de l'intérêt ouvert",
                                          [l["devise"] for l in lignes_pos], [l["net_pct_oi"] for l in lignes_pos], " %",
                                          [(l.get("centile_3ans") or 50) >= 90 or (l.get("centile_3ans") or 50) <= 10
                                           for l in lignes_pos]))
            publier_permanent(etat, "POSITIONNEMENT", f"🧾 **Positionnement** · {pos.get('date', '')}",
                              pos.get("mention", False), pngs("positionnement", imgs), erreurs, morts)
        else:
            f, _ = image("positionnement.png", graphe_positionnement(pos.get("lignes", []), pos.get("date", "")))
            publier_permanent(etat, "POSITIONNEMENT", pos.get("texte", "").strip(), pos.get("mention", False), f,
                              erreurs, morts)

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
