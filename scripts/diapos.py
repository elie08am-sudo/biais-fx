"""Fabrique les diapos (images PNG) publiées sur Discord : texte structuré et graphiques.

Dépendance : matplotlib (qui installe aussi Pillow). Si elle manque, publier.py revient aux
messages texte et le signale. Installation : python -m pip install --quiet matplotlib
"""
import datetime as dt
import io
import os
import re
import textwrap

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

# ---------------------------------------------------------------- thème

L, H = 1600, 900
MARGE = 64
BLANC = (255, 255, 255)
NOIR = (26, 26, 26)
GRIS_TEXTE = (92, 92, 92)
GRIS_CLAIR = (238, 238, 238)
GRIS_LIGNE = (214, 214, 214)
GRIS_BIAIS = {3: (26, 26, 26), 2: (64, 64, 64), 1: (110, 110, 110), 0: (170, 170, 170),
              -1: (110, 110, 110), -2: (64, 64, 64), -3: (26, 26, 26)}
HEX = {"noir": "#1a1a1a", "g1": "#6e6e6e", "g2": "#a6a6a6", "g3": "#d4d4d4", "grille": "#e3e3e3",
       "texte": "#1a1a1a", "doux": "#5c5c5c"}
TEMPS = {"actuel": ("Actuel", HEX["noir"]), "1j": ("Veille", HEX["g1"]),
         "1s": ("1 semaine", HEX["g2"]), "1m": ("1 mois", HEX["g3"])}
NOMS_DEVISES = {"USD": "Dollar américain", "EUR": "Euro", "GBP": "Livre sterling", "JPY": "Yen",
                "CHF": "Franc suisse", "CAD": "Dollar canadien", "AUD": "Dollar australien",
                "NZD": "Dollar néo-zélandais"}
THEMES = {"banque_centrale": "Politique monétaire", "prix_marche": "Anticipations de taux",
          "donnee": "Données économiques", "positionnement": "Positionnement", "flux": "Flux",
          "politique": "Politique et budget", "matieres_premieres": "Matières premières",
          "risque": "Appétit pour le risque", "valorisation": "Valorisation"}


def _police(gras=False):
    nom = "DejaVu Sans:bold" if gras else "DejaVu Sans"
    try:
        return font_manager.findfont(font_manager.FontProperties(family="DejaVu Sans",
                                                                 weight="bold" if gras else "normal"))
    except Exception:  # pragma: no cover
        return nom


_FICHIERS = {False: _police(False), True: _police(True)}
_POLICES = {}


def police(taille, gras=False):
    cle = (taille, gras)
    if cle not in _POLICES:
        _POLICES[cle] = ImageFont.truetype(_FICHIERS[gras], taille)
    return _POLICES[cle]


plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 13, "axes.edgecolor": HEX["g2"],
    "axes.labelcolor": HEX["doux"], "xtick.color": HEX["doux"], "ytick.color": HEX["doux"],
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.grid": True, "grid.color": HEX["grille"], "grid.linestyle": "--", "grid.linewidth": 0.8,
    "axes.axisbelow": True, "legend.frameon": False, "figure.facecolor": "white",
})


def fig_png(fig):
    b = io.BytesIO()
    fig.savefig(b, format="png", dpi=100, facecolor="white")
    plt.close(fig)
    return b.getvalue()


def nettoyer(t):
    """Retire le balisage Discord (gras, liens masqués) pour l'affichage en image."""
    t = str(t or "")
    t = re.sub(r"\[([^\]]+)\]\(<?[^)>]+>?\)", r"\1", t)
    return t.replace("**", "").replace("`", "").strip()


# ---------------------------------------------------------------- mise en page

class Planche:
    """Une suite de diapos. Les blocs passent à la diapo suivante quand la place manque."""

    def __init__(self, titre, sous_titre="", pied=""):
        self.titre, self.sous_titre, self.pied = titre, sous_titre, pied
        self.images = []
        self.section = ""
        self._nouvelle()

    def _nouvelle(self, suite=False):
        self.img = Image.new("RGB", (L, H), BLANC)
        self.d = ImageDraw.Draw(self.img)
        self.d.text((MARGE, 40), self.titre, font=police(40, True), fill=NOIR)
        st = self.sous_titre + (" · suite" if suite else "")
        self.d.text((MARGE, 92), st, font=police(22), fill=GRIS_TEXTE)
        self.d.line((MARGE, 132, L - MARGE, 132), fill=NOIR, width=2)
        self.y = 156
        self.images.append(self.img)
        if suite and self.section:
            self._titre_section(self.section + " (suite)")

    def place(self, hauteur):
        if self.y + hauteur > H - 70:
            self._nouvelle(suite=True)

    def _titre_section(self, texte):
        self.d.text((MARGE, self.y), texte.upper(), font=police(22, True), fill=GRIS_TEXTE)
        self.y += 40

    def section_titre(self, texte):
        self.place(140)
        self.section = texte
        if self.y > 160:
            self.y += 12
        self._titre_section(texte)

    def nouvelle_diapo(self, section=""):
        if self.y > 160:
            self.section = ""
            self._nouvelle()
        if section:
            self.section_titre(section)

    def lignes(self, texte, taille, largeur, gras=False):
        f = police(taille, gras)
        res = []
        for para in nettoyer(texte).split("\n"):
            mots, cour = para.split(), ""
            for m in mots:
                essai = (cour + " " + m).strip()
                if self.d.textlength(essai, font=f) <= largeur:
                    cour = essai
                else:
                    if cour:
                        res.append(cour)
                    cour = m
            res.append(cour)
        return res

    def paragraphe(self, texte, taille=26, gras=False, couleur=NOIR, retrait=0, ecart=10):
        largeur = L - 2 * MARGE - retrait
        lignes = self.lignes(texte, taille, largeur, gras)
        hl = int(taille * 1.35)
        self.place(min(len(lignes), 4) * hl)
        for l in lignes:
            self.place(hl)
            self.d.text((MARGE + retrait, self.y), l, font=police(taille, gras), fill=couleur)
            self.y += hl
        self.y += ecart

    def hauteur_champs(self, champs, taille, larg_label):
        larg = L - 2 * MARGE - larg_label - 24
        hl = int(taille * 1.35)
        return sum(max(1, len(self.lignes(v, taille, larg))) * hl + 6 for _, v in champs if v)

    def champs(self, champs, taille=24, larg_label=300, retrait=0):
        """Liste « étiquette : texte » sur deux colonnes, l'étiquette en gris."""
        larg = L - 2 * MARGE - larg_label - 24 - retrait
        hl = int(taille * 1.35)
        for etiquette, valeur in champs:
            if not nettoyer(valeur):
                continue
            lignes = self.lignes(valeur, taille, larg)
            self.place(min(len(lignes), 3) * hl)
            self.d.text((MARGE + retrait, self.y), etiquette, font=police(taille - 2, True), fill=GRIS_TEXTE)
            for l in lignes:
                self.place(hl)
                self.d.text((MARGE + retrait + larg_label, self.y), l, font=police(taille), fill=NOIR)
                self.y += hl
            self.y += 6

    def badge(self, x, y, texte, fond=GRIS_CLAIR, couleur=NOIR, taille=20):
        f = police(taille, True)
        w = self.d.textlength(texte, font=f) + 24
        self.d.rounded_rectangle((x, y, x + w, y + taille + 14), radius=8, fill=fond)
        self.d.text((x + 12, y + 6), texte, font=f, fill=couleur)
        return w

    def carte(self, numero, titre, badges, champs):
        """Un point développé : titre et étiquettes, puis ses champs. La carte reste d'un seul tenant."""
        larg_titre = L - 2 * MARGE - 40
        t_lignes = self.lignes(f"{numero}. {titre}", 26, larg_titre, True)
        h = len(t_lignes) * 36 + 44 + self.hauteur_champs(champs, 22, 300) + 26
        self.place(h)
        for l in t_lignes:
            self.d.text((MARGE, self.y), l, font=police(26, True), fill=NOIR)
            self.y += 36
        x = MARGE
        for b in badges:
            if b:
                x += self.badge(x, self.y, b, taille=17) + 10
        self.y += 44
        self.champs(champs, taille=22, larg_label=300, retrait=0)
        self.d.line((MARGE, self.y + 4, L - MARGE, self.y + 4), fill=GRIS_LIGNE, width=1)
        self.y += 22

    def tableau(self, entetes, lignes, largeurs, taille=22, gras_col0=True, badges_col=None):
        """Tableau à lignes alternées. `badges_col` : {colonne: fonction texte -> (fond, couleur)}."""
        total = sum(largeurs)
        echelle = (L - 2 * MARGE) / total
        xs, x = [], MARGE
        for w in largeurs:
            xs.append(x)
            x += w * echelle
        hl = int(taille * 1.35)

        def hauteur(cells):
            return max(len(self.lignes(str(c), taille, largeurs[i] * echelle - 20)) for i, c in enumerate(cells)) * hl + 16

        def entete():
            self.d.rectangle((MARGE, self.y, L - MARGE, self.y + hl + 16), fill=NOIR)
            for i, e in enumerate(entetes):
                self.d.text((xs[i] + 10, self.y + 8), e, font=police(taille - 2, True), fill=BLANC)
            self.y += hl + 16

        self.place(hl * 3 + 32)
        entete()
        for n, cells in enumerate(lignes):
            h = hauteur(cells)
            if self.y + h > H - 70:
                self._nouvelle(suite=True)
                entete()
            if n % 2:
                self.d.rectangle((MARGE, self.y, L - MARGE, self.y + h), fill=(247, 247, 247))
            for i, c in enumerate(cells):
                if badges_col and i in badges_col and str(c):
                    fond, coul = badges_col[i](str(c))
                    self.badge(xs[i] + 10, self.y + 6, str(c), fond=fond, couleur=coul, taille=taille - 4)
                    continue
                yy = self.y + 8
                for l in self.lignes(str(c), taille, largeurs[i] * echelle - 20):
                    self.d.text((xs[i] + 10, yy), l, font=police(taille, gras_col0 and i == 0), fill=NOIR)
                    yy += hl
            self.y += h
        self.d.line((MARGE, self.y, L - MARGE, self.y), fill=GRIS_LIGNE, width=1)
        self.y += 18

    def image(self, png, hauteur_max=None):
        im = Image.open(io.BytesIO(png)).convert("RGB")
        larg = L - 2 * MARGE
        hmax = hauteur_max or (H - 70 - 156)
        r = min(larg / im.width, hmax / im.height)
        im = im.resize((int(im.width * r), int(im.height * r)), Image.LANCZOS)
        self.place(im.height)
        self.img.paste(im, (MARGE + (larg - im.width) // 2, self.y))
        self.y += im.height + 12

    def finir(self):
        res = []
        n = len(self.images)
        for i, img in enumerate(self.images, 1):
            d = ImageDraw.Draw(img)
            d.line((MARGE, H - 52, L - MARGE, H - 52), fill=GRIS_LIGNE, width=1)
            pied = nettoyer(self.pied)
            if len(pied) > 150:
                pied = pied[:147] + "…"
            d.text((MARGE, H - 42), pied, font=police(17), fill=GRIS_TEXTE)
            d.text((L - MARGE - 70, H - 42), f"{i}/{n}", font=police(17, True), fill=GRIS_TEXTE)
            b = io.BytesIO()
            img.save(b, format="PNG", optimize=True)
            res.append(b.getvalue())
        return res


# ---------------------------------------------------------------- graphiques

def _fmt_pct(v):
    return f"{v:.0f} %" if v is not None else ""


def graphe_taux(info, largeur=14.7, hauteur=5.6):
    issues = [i for i in info.get("issues", []) if i.get("actuel") is not None]
    if not issues:
        return None
    periodes = [p for p in ("actuel", "1j", "1s", "1m") if any(i.get(p) is not None for i in issues)]
    dates = info.get("dates", {})
    natures = info.get("natures", {})
    fig, ax = plt.subplots(figsize=(largeur, hauteur))
    n = len(periodes)
    w = 0.8 / n
    for k, p in enumerate(periodes):
        nom, coul = TEMPS[p]
        detail = [x for x in (dates.get(p), "presse, approx." if natures.get(p) == "presse" else None) if x]
        lab = nom + (f" ({', '.join(detail)})" if detail else "")
        vals = [i.get(p) for i in issues]
        xs = [j + (k - (n - 1) / 2) * w for j in range(len(issues))]
        barres = ax.bar(xs, [v if v is not None else 0 for v in vals], width=w * 0.92, color=coul, label=lab)
        for b, v in zip(barres, vals):
            if v is not None and v >= 3:
                ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.0f}", ha="center", va="bottom",
                        fontsize=11, color=HEX["doux"])
    ax.set_xticks(range(len(issues)))
    ax.set_xticklabels([i["issue"] for i in issues], fontsize=13)
    ax.set_ylim(0, 105)
    ax.set_yticks(range(0, 101, 20))
    ax.set_yticklabels([f"{v} %" for v in range(0, 101, 20)])
    ax.set_xlabel(info.get("titre_axe", "Issue de la réunion"))
    ax.legend(loc="upper left", ncol=4, fontsize=12, bbox_to_anchor=(0, 1.12))
    ax.set_title(f"{info.get('banque', '?')} · réunion du {info.get('reunion', '?')} · probabilité de chaque issue",
                 loc="left", fontsize=15, color=HEX["texte"], pad=34)
    fig.text(0.01, 0.01, f"Source : {info.get('source', '?')}", fontsize=10, color=HEX["doux"])
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    return fig_png(fig)


def graphe_valeur(l, largeur=14.7, hauteur=5.6):
    s = l.get("serie") or {}
    if not s.get("dates"):
        return None
    dates = [dt.date.fromisoformat(d) for d in s["dates"]]
    fig, ax = plt.subplots(figsize=(largeur, hauteur))
    ax.fill_between(dates, s["bas"], s["haut"], color="#000000", alpha=0.07, linewidth=0,
                    label="Zone de ±1,5 écart-type")
    ax.plot(dates, s["juste"], color=HEX["g1"], linestyle="--", linewidth=1.8, label="Juste valeur (modèle)")
    ax.plot(dates, s["cours"], color=HEX["noir"], linewidth=2.4, label=f"Cours {l['paire']}")
    ax.scatter([dates[-1]], [s["cours"][-1]], color=HEX["noir"], zorder=5, s=30)
    ax.annotate(f"{s['cours'][-1]:.4f}".replace(".", ","), (dates[-1], s["cours"][-1]), xytext=(8, 0),
                textcoords="offset points", va="center", fontsize=12, color=HEX["noir"], fontweight="bold")
    ax.set_title(f"{l['paire']} · cours et juste valeur de court terme (calcul hors échantillon)",
                 loc="left", fontsize=15, color=HEX["texte"], pad=34)
    ax.legend(loc="upper left", ncol=3, fontsize=12, bbox_to_anchor=(0, 1.12))
    import matplotlib.dates as mdates
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
    fig.text(0.01, 0.01, f"Moteurs : {l.get('facteurs', '?')} · estimation glissante sur {l.get('jours_estimation', 120)} "
             f"jours de bourse · R² {l['r2']:.2f}".replace(".", ","), fontsize=10, color=HEX["doux"])
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    return fig_png(fig)


def graphe_ecarts_usd(valeurs, largeur=14.7, hauteur=5.6):
    """Le dollar face à chaque devise : écart à la juste valeur, en écarts-types (vu du dollar)."""
    lignes = [(d, -l["z"], l.get("fiable")) for d, l in valeurs.items() if l.get("z") is not None]
    if not lignes:
        return None
    fig, ax = plt.subplots(figsize=(largeur, hauteur))
    noms = [f"face à {d}" + ("" if f else " (modèle peu fiable)") for d, _, f in lignes]
    vals = [max(-3.5, min(3.5, v)) for _, v, _ in lignes]
    coul = [HEX["noir"] if f and abs(v) >= 1.5 else (HEX["g2"] if f else HEX["g3"]) for _, v, f in lignes]
    ax.barh(noms, vals, color=coul, height=0.6)
    ax.axvline(0, color=HEX["g1"], linewidth=1)
    for s in (-1.5, 1.5):
        ax.axvline(s, color=HEX["g2"], linewidth=1, linestyle=":")
    ax.set_xlim(-3.5, 3.5)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("écart-type (σ) · positif : dollar plus cher que ses moteurs · négatif : moins cher")
    ax.set_title("Dollar · écart à la juste valeur de court terme, paire par paire", loc="left",
                 fontsize=15, color=HEX["texte"], pad=14)
    fig.tight_layout()
    return fig_png(fig)


def graphe_biais(scores, noms_niveaux, largeur=14.7, hauteur=5.2):
    devs = list(scores)
    fig, ax = plt.subplots(figsize=(largeur, hauteur))
    vals = [scores[d] if scores[d] != 0 else 0.06 for d in devs]
    lefts = [0 if scores[d] != 0 else -0.03 for d in devs]
    coul = ["#%02x%02x%02x" % GRIS_BIAIS[scores[d]] for d in devs]
    ax.barh([f"{d}  {noms_niveaux[scores[d]]}" for d in devs], vals, left=lefts, color=coul, height=0.6)
    ax.axvline(0, color=HEX["g1"], linewidth=1)
    ax.set_xlim(-3.2, 3.2)
    ax.set_xticks(range(-3, 4))
    ax.set_xticklabels(["Fort. baissier", "Baissier", "Faibl. baissier", "Neutre", "Faibl. haussier",
                        "Haussier", "Fort. haussier"], fontsize=11)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    return fig_png(fig)


def graphe_barres_h(titre, noms, valeurs, unite="", extremes=None, largeur=14.7, hauteur=5.2):
    fig, ax = plt.subplots(figsize=(largeur, hauteur))
    extremes = extremes or [False] * len(noms)
    coul = [HEX["noir"] if e else HEX["g2"] for e in extremes]
    ax.barh(noms, valeurs, color=coul, height=0.6)
    ax.axvline(0, color=HEX["g1"], linewidth=1)
    m = max([abs(v) for v in valeurs] + [1]) * 1.15
    ax.set_xlim(-m, m)
    for i, v in enumerate(valeurs):
        ax.text(v + (m * 0.01 if v >= 0 else -m * 0.01), i, f"{v:+.1f}{unite}".replace(".", ","),
                va="center", ha="left" if v >= 0 else "right", fontsize=11, color=HEX["doux"])
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.set_title(titre, loc="left", fontsize=15, color=HEX["texte"], pad=14)
    fig.tight_layout()
    return fig_png(fig)


def graphe_chemin(chemin_taux, largeur=14.7, hauteur=5.2):
    lignes = [c for c in chemin_taux if c.get("maintenant") is not None]
    if not lignes:
        return None
    fig, ax = plt.subplots(figsize=(largeur, hauteur))
    xs = range(len(lignes))
    ax.bar([x - 0.2 for x in xs], [c["maintenant"] for c in lignes], width=0.38, color=HEX["noir"], label="Actuel")
    ax.bar([x + 0.2 for x in xs], [c.get("il_y_a_7j") or 0 for c in lignes], width=0.38, color=HEX["g2"],
           label="Il y a 7 jours")
    ax.axhline(0, color=HEX["g1"], linewidth=1)
    ax.set_xticks(list(xs))
    ax.set_xticklabels([c["banque"] for c in lignes])
    ax.set_ylabel("points de base pricés sur 6 mois")
    ax.legend(loc="upper left", ncol=2, bbox_to_anchor=(0, 1.12))
    ax.set_title("Hausses (+) et baisses (−) de taux pricées sur 6 mois", loc="left", fontsize=15,
                 color=HEX["texte"], pad=34)
    fig.tight_layout()
    return fig_png(fig)


# ---------------------------------------------------------------- diapos par salon

def _src(p):
    return nettoyer(p.get("source"))


def _date_courte(x):
    try:
        return dt.date.fromisoformat(str(x)[:10]).strftime("%d/%m")
    except ValueError:
        return ""


def evenements_depuis(a_venir):
    """Accepte une liste structurée ou la chaîne « jour 11/12 08:00 PIB · … »."""
    if isinstance(a_venir, list):
        return [[e.get("quand", ""), e.get("evenement", ""), e.get("attendu", ""), e.get("enjeu", "")] for e in a_venir]
    return [[m.strip(), "", "", ""] for m in nettoyer(a_venir).split(" · ") if m.strip()]


def diapos_devise(dev, bloc, horo, statut, niveaux, solde, valeur=None, valeurs_toutes=None, image_taux=None):
    score = {v.lower(): k for k, v in niveaux.items()}.get(str(bloc.get("niveau", "")).lower(), 0)
    sources = sorted({_src(p) for c in ("haussiers", "baissiers") for p in bloc.get(c) or [] if _src(p)})
    pied = "Sources : " + ", ".join(sources) if sources else "Biais FX"
    if bloc.get("verification"):
        pied = f"Note de vérification : {nettoyer(bloc['verification'])} · " + pied
    pl = Planche(f"{dev} · {NOMS_DEVISES.get(dev, '')}",
                 f"Biais 7-14 jours · mis à jour {horo}" + (f" · {statut}" if statut else ""), pied)
    # Diapo 1 : synthèse
    pl.badge(L - MARGE - 420, 44, f"{bloc.get('niveau', '?')}", fond=GRIS_BIAIS[score],
             couleur=BLANC if abs(score) >= 1 else NOIR, taille=26)
    pl.d.text((L - MARGE - 420, 96), f"en place depuis le {nettoyer(bloc.get('depuis'))}", font=police(18),
              fill=GRIS_TEXTE)
    pl.section_titre("Synthèse")
    pl.champs([("Lecture", bloc.get("resume")), ("Fond (1-3 mois)", bloc.get("fond")),
               ("Réaction du marché", bloc.get("reaction")), ("Changement", bloc.get("changement")),
               ("Nouveau", bloc.get("nouveau"))], taille=24)
    h, b, penche = solde
    pl.section_titre("Décision")
    sens = {1: "court terme haussier (+1)", -1: "court terme baissier (−1)", 0: "court terme équilibré (0)"}[penche]
    try:
        fs = int(bloc.get("fond_score"))
        fond_txt = f"{niveaux[fs]} ({fs:+d})".replace("(+0)", "(0)")
    except (TypeError, ValueError, KeyError):
        fond_txt = "?"
    pl.champs([("Calcul", f"Fond {fond_txt} · facteurs haussiers {h} pts contre baissiers {b} pts "
                          f"(fort 3, moyen 2, faible 1) → {sens} → {bloc.get('niveau')}"),
               ("Maintien", bloc.get("maintien")),
               ("Pas plus haut", bloc.get("pas_plus_haut")), ("Pas plus bas", bloc.get("pas_plus_bas"))], taille=24)
    lignes = []
    for sens_txt, cle in (("Hausse", "haussiers"), ("Baisse", "baissiers")):
        for p in sorted(bloc.get(cle) or [], key=lambda p: -{"fort": 3, "moyen": 2, "faible": 1}.get(
                str(p.get("poids", "")).lower(), 0)):
            lignes.append([sens_txt, nettoyer(p.get("titre") or p.get("point")),
                           THEMES.get(p.get("type"), ""), str(p.get("poids", "")).capitalize(),
                           _date_courte(p.get("quand"))])
    if lignes:
        pl.section_titre("Facteurs retenus")
        pl.tableau(["Sens", "Facteur", "Thème", "Poids", "Échéance"], lignes, [1.1, 6.2, 2.4, 1.1, 1.2], taille=21)
    # Diapo : moteurs
    drivers = bloc.get("drivers") or []
    if drivers:
        pl.nouvelle_diapo("Ce qui fait bouger la devise actuellement")
        for i, d in enumerate(drivers, 1):
            pl.carte(i, nettoyer(d.get("nom")),
                     [f"Lien {str(d.get('force', '')).lower()}", f"depuis le {nettoyer(d.get('depuis'))}" if d.get("depuis") else ""],
                     [("Preuve", d.get("preuve")), ("Pourquoi il domine", d.get("pourquoi")), ("Source", d.get("source"))])
    # Diapos : facteurs haussiers puis baissiers
    for cle, titre in (("haussiers", "Facteurs haussiers"), ("baissiers", "Facteurs baissiers")):
        pts = sorted(bloc.get(cle) or [], key=lambda p: -{"fort": 3, "moyen": 2, "faible": 1}.get(
            str(p.get("poids", "")).lower(), 0))
        if not pts:
            continue
        pl.nouvelle_diapo(titre)
        for i, p in enumerate(pts, 1):
            pl.carte(i, nettoyer(p.get("titre") or p.get("point")),
                     [str(p.get("poids", "")).capitalize(), THEMES.get(p.get("type"), ""),
                      f"échéance {_date_courte(p.get('quand'))}" if p.get("quand") else ""],
                     [("Fait", p.get("fait") or p.get("point")), ("Mécanisme", p.get("mecanisme")),
                      ("Déjà dans les prix", p.get("deja_price")), ("Reste à jouer", p.get("reste")),
                      ("Source", f"{_src(p)} ({_date_courte(p.get('date'))})" if _src(p) else "")])
    # Diapo : politique monétaire
    if bloc.get("taux_ligne") or image_taux:
        pl.nouvelle_diapo("Politique monétaire · anticipations de taux")
        if bloc.get("taux_ligne"):
            pl.paragraphe(bloc["taux_ligne"], taille=24)
        if image_taux:
            pl.image(image_taux, hauteur_max=H - 70 - pl.y)
    # Diapo : valorisation
    if valeur or (dev == "USD" and valeurs_toutes):
        pl.nouvelle_diapo("Valorisation · le cours face à ses moteurs")
        if valeur:
            hist = valeur.get("historique") or {}
            ep = hist.get("episodes") or 0
            if ep:
                hist_txt = (f"sur {hist.get('jours_testes')} jours, {ep} franchissements de ±1,5 σ : écart réduit de moitié "
                            f"en {hist.get('horizon_jours')} jours dans {hist.get('ecart_reduit_de_moitie_pct')} % des cas, "
                            f"cours allé vers la juste valeur dans {hist.get('cours_vers_juste_valeur_pct')} % des cas")
            else:
                hist_txt = "aucun franchissement de ±1,5 σ sur la période testée"
            sg = lambda x: ("+" if x >= 0 else "") + f"{x}".replace(".", ",")  # noqa: E731
            pl.tableau(["Cours", "Juste valeur", "Écart", "Écart-type (z)", "R²", "Lecture"],
                       [[str(valeur["cours"]).replace(".", ","), str(valeur["juste_valeur"]).replace(".", ","),
                         sg(valeur["ecart_pct"]) + " %", sg(valeur["z"]), str(valeur["r2"]).replace(".", ","),
                         valeur.get("lecture", "")]], [1.3, 1.5, 1.1, 1.5, 0.8, 3.0], taille=21, gras_col0=False)
            pl.champs([("Sur 20 jours", f"écart de taux {sg(valeur['var_spread_20j_pb'])} pb, cours "
                                        f"{sg(valeur['var_cours_20j_pct'])} %, corrélation des variations "
                                        f"{str(valeur.get('corr_ecart_taux_20j')).replace('.', ',')}"),
                       ("Historique", hist_txt)], taille=20, larg_label=220)
            png = graphe_valeur(valeur, hauteur=4.6)
            if png:
                pl.image(png, hauteur_max=H - 70 - pl.y)
        elif dev == "USD":
            png = graphe_ecarts_usd(valeurs_toutes)
            if png:
                pl.image(png)
    # Diapo : calendrier
    ev = evenements_depuis(bloc.get("agenda") or bloc.get("a_venir") or [])
    if ev:
        pl.nouvelle_diapo("Calendrier · 14 prochains jours")
        pl.tableau(["Date et heure", "Événement", "Attendu", "Enjeu"], ev, [2.6, 4, 1.6, 4.2], taille=21)
    return pl.finir()


def diapo_tableau(lignes, horo, scores, niveaux, fiabilite=""):
    pl = Planche("Biais FX · horizon 7 à 14 jours", f"Mis à jour {horo}",
                 fiabilite or "Historique du bot : moins de 8 semaines, pas encore de mesure de réussite")

    def couleur(texte):
        s = {v.lower(): k for k, v in niveaux.items()}.get(texte.lower(), 0)
        return GRIS_BIAIS[s], (BLANC if abs(s) >= 1 else NOIR)
    rows = [[l.get("devise", ""), l.get("biais", ""), l.get("fond", ""), l.get("depuis", ""),
             l.get("moteur", ""), l.get("prochain", "")] for l in lignes]
    pl.tableau(["Devise", "Biais", "Fond 1-3 mois", "Depuis", "Moteur actuel", "Prochain rendez-vous"], rows,
               [1, 2.4, 1.9, 1.1, 3.2, 3.4], taille=22, badges_col={1: couleur})
    imgs = pl.finir()
    imgs.append(graphe_biais(scores, niveaux))
    return imgs


def diapo_table_simple(titre, sous_titre, entetes, lignes, largeurs, pied=""):
    pl = Planche(titre, sous_titre, pied)
    pl.tableau(entetes, lignes, largeurs, taille=21)
    return pl.finir()


def diapo_texte(titre, sous_titre, texte, pied=""):
    """Secours quand le bloc n'est pas structuré : le texte, mis en page."""
    pl = Planche(titre, sous_titre, pied)
    propre = re.sub(r"```\w*", "", str(texte or ""))
    for para in [p for p in propre.split("\n") if p.strip()]:
        pl.paragraphe(para, taille=22, ecart=4)
    return pl.finir()


def diapo_themes(themes, horo):
    """Salon global : un thème par carte (titre, faits, devises concernées, ce qui change)."""
    pl = Planche("Thèmes du marché", f"Mis à jour {horo}", "Thèmes qui touchent plusieurs devises")
    for i, t in enumerate(themes, 1):
        pl.carte(i, nettoyer(t.get("titre")), [nettoyer(t.get("devises", ""))],
                 [("Faits", t.get("faits")), ("Effet sur les devises", t.get("effet")),
                  ("Ce qui a changé", t.get("change")), ("Source", t.get("source"))])
    return pl.finir()
