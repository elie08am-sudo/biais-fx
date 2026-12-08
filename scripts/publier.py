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
FOND = "#f7f7f7"
TEXTE = "#222222"
TEXTE_DOUX = "#555555"
GRILLE = "#d4d4d4"
BLEUS = {"actuel": "#3f6fad", "1j": "#a3c0e3", "1s": "#c3d7ec", "1m": "#e1ebf6"}
LIBELLES_TEMPS = {"actuel": "Actuel", "1j": "1 j", "1s": "1 sem.", "1m": "1 mois"}
GRIS_AVANT = "#b9bcc2"
VERT = "#2e9e4f"
ROUGE = "#d93f33"
GRIS = "#9aa0a6"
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
        "data": donnees, "backgroundColor": [COULEURS[s] for s in scores], "borderRadius": 2,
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
    return issues


def graphe_taux(info):
    """Comme FedWatch : une colonne par issue, une barre par date (actuel, 1 j, 1 sem., 1 mois), en %."""
    issues = normaliser_issues(info)
    if not issues:
        return None
    periodes = [p for p in ("actuel", "1j", "1s", "1m") if any(i.get(p) is not None for i in issues)]
    if len(periodes) < 2:
        return None  # une barre seule ne montre aucun mouvement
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


def graphe_avis(dev, avis, date):
    """Même style que les autres : trois colonnes, baissiers, neutres, haussiers, en nombre d'avis."""
    h, n, b = (int(avis.get(k, 0) or 0) for k in ("haussiers", "neutres", "baissiers"))
    if h + n + b == 0:
        return None
    opts = options_base(f"{dev} · avis des analystes sur 7 jours",
                        f"{avis.get('organisations', h + n + b)} organisations · {date}",
                        echelle={"min": 0, "max": max(h, n, b) + 1, "ticks": {"stepSize": 1, "precision": 0}})
    opts["plugins"]["legend"] = {"display": False}
    return {"type": "bar", "data": {"labels": ["Baissiers", "Neutres", "Haussiers"], "datasets": [{
        "data": [b, n, h], "backgroundColor": [ROUGE, GRIS, VERT], "borderRadius": 2,
        "categoryPercentage": 0.7, "barPercentage": 0.9}]}, "options": opts}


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
        couleurs.append("#a50e0e" if extreme else (VERT if l["net_pct_oi"] >= 0 else ROUGE))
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
            couleur, nom = COULEURS[s], NIVEAUX[s]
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


def puce_point(p):
    poids = txt(p.get("poids")).lower()
    s = f"• **{poids.capitalize()}** · {txt(p.get('point'))}"
    src = lien_source(p)
    return s + (f" · {src}" if src else "")


def puce_neutre(p):
    s = f"• {txt(p.get('point'))} → *{txt(p.get('pourquoi'))}*"
    src = lien_source(p)
    return s + (f" · {src}" if src else "")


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
    """Renvoie (messages_analyse, messages_donnees) : deux groupes de textes."""
    if not est_structure(bloc):
        return [txt(bloc.get("texte"))], []
    niveau = txt(bloc.get("niveau"))
    score = SCORE_PAR_NOM.get(niveau.lower(), 0)
    tete = [f"{PASTILLES.get(score, '⚪')} **{dev} · {niveau}** · depuis le {txt(bloc.get('depuis'))}",
            f"-# Mis à jour {horo}" + (f" · {statut}" if statut else ""),
            f"**En bref :** {txt(bloc.get('resume'))}",
            f"**Fond (1-3 mois) :** {txt(bloc.get('fond'))}",
            f"**Moteur du moment :** {txt(bloc.get('moteur'))}"]
    if txt(bloc.get("changement")):
        tete.append(f"**Changé :** {txt(bloc.get('changement'))}")
    if txt(bloc.get("nouveau")):
        tete.append(f"**Nouveau :** {txt(bloc.get('nouveau'))}")
    h = ["🟢 **Ce qui pousse à la hausse**"] + [puce_point(p) for p in tri_points(bloc.get("haussiers"))]
    b = ["🔴 **Ce qui pousse à la baisse**"] + [puce_point(p) for p in tri_points(bloc.get("baissiers"))]
    n = ["⚪ **Ce qui compte peu, et pourquoi**"] + [puce_neutre(p) for p in bloc.get("neutres") or []]
    pq = [f"⚖️ **Pourquoi « {niveau} »**",
          f"• **Pas plus haut :** {txt(bloc.get('pas_plus_haut'))}",
          f"• **Pas plus bas :** {txt(bloc.get('pas_plus_bas'))}"]
    ch = bloc.get("changerait") or {}
    cg = ["🔁 **Ce qui ferait changer**",
          f"• **Vers la hausse :** {txt(ch.get('hausse'))}",
          f"• **Vers la baisse :** {txt(ch.get('baisse'))}"]
    analyse = empaqueter(["\n".join(tete), "\n".join(h), "\n".join(b), "\n".join(n),
                          "\n".join(pq), "\n".join(cg)])

    donnees = [f"📊 **{dev} · chiffres et réponses**"]
    for cle, nom in (("taux_ligne", "Taux"), ("a_venir", "À venir"), ("avis_ligne", "Avis")):
        if txt(bloc.get(cle)):
            donnees.append(f"**{nom} :** {txt(bloc.get(cle))}")
    obj = ["❓ **Si on te dit…**"]
    for o in bloc.get("objections") or []:
        src = lien_source(o)
        obj.append(f"> « {txt(o.get('question'))} »\n→ {txt(o.get('reponse'))}" + (f" · {src}" if src else ""))
    pied = f"-# Vérification incomplète : {txt(bloc.get('verification'))}" if txt(bloc.get("verification")) else ""
    return analyse, empaqueter(["\n".join(donnees), "\n".join(obj), pied])


def date_valide(x):
    try:
        d = dt.date.fromisoformat(txt(x)[:10])
    except ValueError:
        return False
    return d <= maintenant_paris().date() + dt.timedelta(days=1)


def verifier_devise(dev, bloc):
    """Contrôle les messages structurés : rien de vide, chaque point sourcé et daté."""
    pb = []
    if not est_structure(bloc):
        return pb
    if txt(bloc.get("niveau")).lower() not in SCORE_PAR_NOM:
        pb.append(f"{dev} : « niveau » doit être un des 7 degrés de l'échelle")
    for cle in ("depuis", "resume", "fond", "moteur", "pas_plus_haut", "pas_plus_bas"):
        if not txt(bloc.get(cle)):
            pb.append(f"{dev} : champ « {cle} » vide")
    ch = bloc.get("changerait") or {}
    for cle in ("hausse", "baisse"):
        if not txt(ch.get(cle)):
            pb.append(f"{dev} : « changerait.{cle} » vide")
    for cat in ("haussiers", "baissiers", "neutres"):
        liste = bloc.get(cat) or []
        if not liste:
            pb.append(f"{dev} : aucun point dans « {cat} » (il y en a toujours au moins un : cherche-le)")
        for i, p in enumerate(liste, 1):
            requis = ["point", "source", "date"] + (["pourquoi"] if cat == "neutres" else ["poids"])
            manque = [k for k in requis if not txt(p.get(k))]
            if manque:
                pb.append(f"{dev}, {cat} {i} : il manque {', '.join(manque)}")
            if cat != "neutres" and txt(p.get("poids")) and txt(p.get("poids")).lower() not in POIDS:
                pb.append(f"{dev}, {cat} {i} : poids « {p.get('poids')} » (fort, moyen ou faible)")
            if txt(p.get("date")) and not date_valide(p.get("date")):
                pb.append(f"{dev}, {cat} {i} : date « {p.get('date')} » illisible ou future (AAAA-MM-JJ)")
    objs = bloc.get("objections") or []
    if len(objs) < 2:
        pb.append(f"{dev} : il faut au moins 2 objections avec leur réponse")
    for i, o in enumerate(objs, 1):
        manque = [k for k in ("question", "reponse", "source") if not txt(o.get(k))]
        if manque:
            pb.append(f"{dev}, objection {i} : il manque {', '.join(manque)}")
    return pb


# ---------------------------------------------------------------- enregistrement des données

COLONNES_TAUX = ["date_releve", "banque", "reunion", "issue", "probabilite", "pb_6_mois", "source", "nature"]
COLONNES_ARGS = ["horodatage", "devise", "niveau", "categorie", "poids", "point", "pourquoi",
                 "source", "lien", "date_source"]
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


def completer_taux(info, historique, aujourd_hui):
    """Remplit 1 j, 1 sem. et 1 mois manquants avec le relevé le plus proche de taux.csv."""
    issues = info.get("issues") or []
    dates, natures = info.setdefault("dates", {}), info.setdefault("natures", {})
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
            ecart = (aujourd_hui - d).days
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
                        d, nature = jour, "releve"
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
                                   "categorie": cat, "poids": txt(p.get("poids")), "point": txt(p.get("point")),
                                   "pourquoi": txt(p.get("pourquoi")), "source": txt(p.get("source")),
                                   "lien": txt(p.get("lien")), "date_source": txt(p.get("date"))})
            for o in bloc.get("objections") or []:
                lignes.append({"horodatage": horo, "devise": dev, "niveau": txt(bloc.get("niveau")),
                               "categorie": "objection", "point": txt(o.get("question")),
                               "pourquoi": txt(o.get("reponse")), "source": txt(o.get("source")),
                               "lien": txt(o.get("lien"))})
            n_args += len(lignes)
            if not SIMULATION:
                existe = os.path.exists(chemin("arguments.csv"))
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


# ---------------------------------------------------------------- publication

def publier_permanent(etat, salon, textes, mention, images, erreurs, morts, index_images=0):
    """Publie un ou plusieurs messages, garde leurs identifiants, puis supprime les anciens.

    La mention éventuelle n'est mise que sur le premier message ; les images vont sur le
    message numéro `index_images`."""
    if isinstance(textes, str):
        textes = [textes]
    textes = [t for t in textes if t and t.strip()]
    if not textes:
        return
    ids = etat.setdefault("messages_discord", {})
    if salon in morts:
        return
    nouveaux = []
    for n, texte in enumerate(textes):
        try:
            nouveaux.append(envoyer(salon, texte, mention and n == 0,
                                    images if n == min(index_images, len(textes) - 1) else None))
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
    ids[salon] = nouveaux if complet else nouveaux + anciens
    if not SIMULATION:
        ecrire_json("etat.json", etat)  # on garde les identifiants tout de suite
    if complet:
        for ancien in anciens:
            supprimer(salon, ancien)
    noter(f"ok #{salon.lower()} ({len(nouveaux)} message(s))" if complet
          else f"PARTIEL #{salon.lower()} : {len(nouveaux)}/{len(textes)} message(s)")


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
    args = p.parse_args()
    SIMULATION = args.simulation

    etat = lire_json("etat.json", {}) or {}
    if args.test:
        mode_test(etat)
        return

    pub = lire_json(args.source)
    if not pub:
        erreur(f"{args.source} est absent : Claude doit l'écrire avant de lancer ce script.")

    problemes = verifier_affirmations(pub)
    for dev in DEVISES:
        problemes += verifier_devise(dev, (pub.get("devises") or {}).get(dev))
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

    # 2 bis. Thèmes globaux
    g = pub.get("global")
    if g:
        publier_permanent(etat, "GLOBAL", g["texte"].strip(), g.get("mention", False), [], erreurs, morts)

    # 3. Salons des devises : l'analyse en points, puis les chiffres et les réponses
    statut = pub.get("statut_marche", "")
    for dev in DEVISES:
        bloc = (pub.get("devises") or {}).get(dev)
        if not bloc:
            continue
        fichiers, secours = [], ""
        taux = bloc.get("taux")
        if taux:
            f, s_ = image(f"taux_{dev}.png", graphe_taux(taux), secours_taux(taux))
            fichiers += f
            secours += s_
        avis = bloc.get("avis")
        if avis:
            f, _ = image(f"avis_{dev}.png", graphe_avis(dev, avis, horo))
            fichiers += f
        analyse, donnees = composer_devise(dev, bloc, horo, statut)
        if donnees:
            donnees[0] += secours
        else:
            analyse[-1] += secours
        textes = analyse + donnees
        publier_permanent(etat, dev, textes, bloc.get("mention", False), fichiers, erreurs, morts,
                          index_images=len(analyse) if donnees else len(analyse) - 1)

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
