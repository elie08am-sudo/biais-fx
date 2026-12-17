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
TEMPS = {"actuel": ("Actuel", HEX["noir"]), "1j": ("Cotation précédente", HEX["g1"]),
         "1s": ("≈ 1 semaine", HEX["g2"]), "1m": ("≈ 1 mois", HEX["g3"])}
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
    """Une suite de pages. Les blocs passent à la page suivante quand la place manque.
    `taille` : (largeur, hauteur) en pixels ; `k` : facteur appliqué à toutes les polices."""

    def __init__(self, titre, sous_titre="", pied="", taille=(L, H), k=1.0, marge=MARGE):
        self.titre, self.sous_titre, self.pied = titre, sous_titre, pied
        self.L, self.H, self.k, self.M = taille[0], taille[1], k, marge
        self.images = []
        self.section = ""
        self._nouvelle()

    def t(self, taille):
        return max(9, round(taille * self.k))

    def f(self, taille, gras=False):
        return police(self.t(taille), gras)

    def hl(self, taille):
        return int(self.t(taille) * 1.35)

    @property
    def bas(self):
        return self.H - self.t(70)

    def _nouvelle(self, suite=False):
        self.img = Image.new("RGB", (self.L, self.H), BLANC)
        self.d = ImageDraw.Draw(self.img)
        y = self.t(40)
        self.d.text((self.M, y), self.titre, font=self.f(40, True), fill=NOIR)
        y += self.hl(40)
        st = self.sous_titre + (" · suite" if suite else "")
        self.d.text((self.M, y), st, font=self.f(22), fill=GRIS_TEXTE)
        y += self.hl(22) + self.t(8)
        self.d.line((self.M, y, self.L - self.M, y), fill=NOIR, width=2)
        self.y = self.haut = y + self.t(22)
        self.images.append(self.img)
        if suite and self.section:
            self._titre_section(self.section + " (suite)")

    def place(self, hauteur):
        if self.y + hauteur > self.bas:
            self._nouvelle(suite=True)

    def _titre_section(self, texte):
        self.d.text((self.M, self.y), texte.upper(), font=self.f(22, True), fill=GRIS_TEXTE)
        self.y += self.hl(22) + self.t(8)

    def section_titre(self, texte):
        self.place(self.t(140))
        self.section = texte
        if self.y > self.haut + 4:
            self.y += self.t(12)
        self._titre_section(texte)

    def nouvelle_diapo(self, section=""):
        if self.y > self.haut + 4:
            self.section = ""
            self._nouvelle()
        if section:
            self.section_titre(section)

    def lignes(self, texte, taille, largeur, gras=False):
        fo = self.f(taille, gras)
        res = []
        for para in nettoyer(texte).split("\n"):
            mots, cour = para.split(), ""
            for m in mots:
                essai = (cour + " " + m).strip()
                if self.d.textlength(essai, font=fo) <= largeur:
                    cour = essai
                else:
                    if cour:
                        res.append(cour)
                    cour = m
            res.append(cour)
        return res

    def paragraphe(self, texte, taille=26, gras=False, couleur=NOIR, retrait=0, ecart=10):
        largeur = self.L - 2 * self.M - retrait
        lignes = self.lignes(texte, taille, largeur, gras)
        hl = self.hl(taille)
        self.place(min(len(lignes), 4) * hl)
        for l in lignes:
            self.place(hl)
            self.d.text((self.M + retrait, self.y), l, font=self.f(taille, gras), fill=couleur)
            self.y += hl
        self.y += self.t(ecart)

    def hauteur_champs(self, champs, taille, larg_label, largeur=None):
        larg = (largeur or self.L - 2 * self.M) - self.t(larg_label) - 24
        return sum(max(1, len(self.lignes(v, taille, larg))) * self.hl(taille) + 6 for _, v in champs if nettoyer(v))

    def champs(self, champs, taille=24, larg_label=300, retrait=0, x0=None, largeur=None, y=None):
        """Liste « étiquette : texte » sur deux colonnes. Avec x0/largeur/y : bloc placé librement
        (colonne), sans saut de page ; renvoie la hauteur utilisée."""
        libre = x0 is not None
        x = (x0 if libre else self.M) + retrait
        larg_totale = largeur or (self.L - 2 * self.M - retrait)
        lab = self.t(larg_label)
        larg = larg_totale - lab - 24
        hl = self.hl(taille)
        yy = y if libre else self.y
        for etiquette, valeur in champs:
            if not nettoyer(valeur):
                continue
            lignes = self.lignes(valeur, taille, larg)
            if not libre:
                self.place(min(len(lignes), 3) * hl)
                yy = self.y
            self.d.text((x, yy), etiquette, font=self.f(taille - 2, True), fill=GRIS_TEXTE)
            for l in lignes:
                if not libre:
                    self.place(hl)
                    yy = self.y
                self.d.text((x + lab, yy), l, font=self.f(taille), fill=NOIR)
                yy += hl
                if not libre:
                    self.y = yy
            yy += 6
            if not libre:
                self.y = yy
        return yy - (y if libre else 0)

    def badge(self, x, y, texte, fond=GRIS_CLAIR, couleur=NOIR, taille=20):
        fo = self.f(taille, True)
        w = self.d.textlength(texte, font=fo) + self.t(24)
        self.d.rounded_rectangle((x, y, x + w, y + self.t(taille) + self.t(14)), radius=8, fill=fond)
        self.d.text((x + self.t(12), y + self.t(6)), texte, font=fo, fill=couleur)
        return w

    def carte(self, numero, titre, badges, champs):
        """Un point développé : titre et étiquettes, puis ses champs. La carte reste d'un seul tenant."""
        larg_titre = self.L - 2 * self.M - 40
        t_lignes = self.lignes(f"{numero}. {titre}", 26, larg_titre, True)
        h = len(t_lignes) * self.hl(26) + self.t(44) + self.hauteur_champs(champs, 22, 300) + self.t(26)
        self.place(h)
        for l in t_lignes:
            self.d.text((self.M, self.y), l, font=self.f(26, True), fill=NOIR)
            self.y += self.hl(26)
        x = self.M
        for b in badges:
            if b:
                x += self.badge(x, self.y, b, taille=17) + 10
        self.y += self.t(44)
        self.champs(champs, taille=22, larg_label=300)
        self.d.line((self.M, self.y + 4, self.L - self.M, self.y + 4), fill=GRIS_LIGNE, width=1)
        self.y += self.t(22)

    def tableau(self, entetes, lignes, largeurs, taille=22, gras_col0=True, badges_col=None):
        """Tableau à lignes alternées. `badges_col` : {colonne: fonction texte -> (fond, couleur)}."""
        total = sum(largeurs)
        echelle = (self.L - 2 * self.M) / total
        xs, x = [], self.M
        for w in largeurs:
            xs.append(x)
            x += w * echelle
        hl = self.hl(taille)
        pad = self.t(8)

        def hauteur(cells):
            return max(len(self.lignes(str(c), taille, largeurs[i] * echelle - 20, gras_col0 and i == 0))
                       for i, c in enumerate(cells)) * hl + 2 * pad

        def entete():
            h = max(len(self.lignes(e, taille - 2, largeurs[i] * echelle - 20, True)) for i, e in enumerate(entetes))
            self.d.rectangle((self.M, self.y, self.L - self.M, self.y + h * hl + 2 * pad), fill=NOIR)
            for i, e in enumerate(entetes):
                yy = self.y + pad
                for l in self.lignes(e, taille - 2, largeurs[i] * echelle - 20, True):
                    self.d.text((xs[i] + 10, yy), l, font=self.f(taille - 2, True), fill=BLANC)
                    yy += hl
            self.y += h * hl + 2 * pad

        self.place(hl * 3 + 4 * pad)
        entete()
        for n, cells in enumerate(lignes):
            h = hauteur(cells)
            if self.y + h > self.bas:
                self._nouvelle(suite=True)
                entete()
            if n % 2:
                self.d.rectangle((self.M, self.y, self.L - self.M, self.y + h), fill=(247, 247, 247))
            for i, c in enumerate(cells):
                if badges_col and i in badges_col and str(c):
                    fond, coul = badges_col[i](str(c))
                    self.badge(xs[i] + 10, self.y + 6, str(c), fond=fond, couleur=coul, taille=taille - 4)
                    continue
                yy = self.y + pad
                for l in self.lignes(str(c), taille, largeurs[i] * echelle - 20, gras_col0 and i == 0):
                    self.d.text((xs[i] + 10, yy), l, font=self.f(taille, gras_col0 and i == 0), fill=NOIR)
                    yy += hl
            self.y += h
        self.d.line((self.M, self.y, self.L - self.M, self.y), fill=GRIS_LIGNE, width=1)
        self.y += self.t(18)

    def _ajuste(self, png, larg, hmax):
        im = Image.open(io.BytesIO(png)).convert("RGB")
        r = min(larg / im.width, hmax / im.height)
        return im.resize((int(im.width * r), int(im.height * r)), Image.LANCZOS)

    def image(self, png, hauteur_max=None):
        larg = self.L - 2 * self.M
        im = self._ajuste(png, larg, hauteur_max or (self.bas - self.haut))
        self.place(im.height)
        self.img.paste(im, (self.M + (larg - im.width) // 2, self.y))
        self.y += im.height + 12

    def images_cote(self, pngs, hauteur):
        """Plusieurs graphiques côte à côte, sur une même ligne."""
        pngs = [p for p in pngs if p]
        if not pngs:
            return
        ecart = self.t(24)
        larg = (self.L - 2 * self.M - ecart * (len(pngs) - 1)) // len(pngs)
        ims = [self._ajuste(p, larg, hauteur) for p in pngs]
        self.place(max(i.height for i in ims))
        x = self.M
        for im in ims:
            self.img.paste(im, (x, self.y))
            x += larg + ecart
        self.y += max(i.height for i in ims) + 12

    def finir(self):
        res = []
        n = len(self.images)
        for i, img in enumerate(self.images, 1):
            d = ImageDraw.Draw(img)
            yb = self.H - self.t(52)
            d.line((self.M, yb, self.L - self.M, yb), fill=GRIS_LIGNE, width=1)
            pied = nettoyer(self.pied)
            fo = self.f(17)
            while pied and d.textlength(pied, font=fo) > self.L - 2 * self.M - self.t(90):
                pied = pied[:-12] + "…"
            d.text((self.M, yb + self.t(10)), pied, font=fo, fill=GRIS_TEXTE)
            d.text((self.L - self.M - self.t(70), yb + self.t(10)), f"{i}/{n}", font=self.f(17, True), fill=GRIS_TEXTE)
            res.append(img)
        return res


def en_png(images):
    res = []
    for img in images:
        b = io.BytesIO()
        img.save(b, format="PNG")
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
        if p == "actuel" and dates.get("actuel"):
            detail = [f"coté le {dates['actuel']}"]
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
    if largeur > 10:
        ax.legend(loc="upper left", ncol=4, fontsize=12, bbox_to_anchor=(0, 1.12))
    else:
        ax.legend(loc="upper center", ncol=2, fontsize=11, bbox_to_anchor=(0.5, -0.2))
    ax.set_title(f"{info.get('banque', '?')} · réunion du {info.get('reunion', '?')} · probabilité de chaque issue",
                 loc="left", fontsize=15, color=HEX["texte"], pad=34 if largeur > 10 else 12)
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
    ax.set_title(f"{l['paire']} · cours et juste valeur de court terme" + (" (hors échantillon)" if largeur > 10 else ""),
                 loc="left", fontsize=15, color=HEX["texte"], pad=34 if largeur > 10 else 12)
    if largeur > 10:
        ax.legend(loc="upper left", ncol=3, fontsize=12, bbox_to_anchor=(0, 1.12))
    else:
        ax.legend(loc="upper center", ncol=3, fontsize=10, bbox_to_anchor=(0.5, -0.1))
    import matplotlib.dates as mdates
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
    fig.text(0.01, 0.01, f"Moteurs : {l.get('facteurs', '?')} · {l.get('jours_estimation', 120)} jours · "
             f"R² {l['r2']:.2f}".replace(".", ","), fontsize=10, color=HEX["doux"])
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
    if largeur > 10:
        ax.set_xlabel("écart-type (σ) · positif : dollar plus cher que ses moteurs · négatif : moins cher")
        titre = "Dollar · écart à la juste valeur de court terme, paire par paire"
    else:
        ax.set_xlabel("σ · positif : dollar cher · négatif : bon marché")
        titre = "Dollar · écart à la juste valeur"
    ax.set_title(titre, loc="left", fontsize=15, color=HEX["texte"], pad=14)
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


A4 = (1654, 2339)  # A4 portrait à 200 points par pouce


def _sg(x, n=2):
    return ("+" if x >= 0 else "") + f"{x:.{n}f}".replace(".", ",")


def page_devise(dev, bloc, horo, statut, niveaux, solde, valeur=None, valeurs_toutes=None, info_taux=None):
    """Le daily d'une devise sur une page A4 : tout le dossier, police réduite pour tenir.
    Renvoie une liste d'images PIL (une seule page sauf contenu exceptionnellement long)."""
    score = {v.lower(): k for k, v in niveaux.items()}.get(str(bloc.get("niveau", "")).lower(), 0)
    sources = sorted({_src(p) for c in ("haussiers", "baissiers") for p in bloc.get(c) or [] if _src(p)})
    pied = "Sources : " + ", ".join(sources) if sources else "Biais FX"
    if bloc.get("verification"):
        pied = f"Vérification : {nettoyer(bloc['verification'])} · " + pied
    png_taux = graphe_taux(info_taux, largeur=8.6, hauteur=5.4) if info_taux else None
    if valeur:
        png_val = graphe_valeur(valeur, largeur=8.6, hauteur=5.4)
    elif dev == "USD" and valeurs_toutes:
        png_val = graphe_ecarts_usd(valeurs_toutes, largeur=8.6, hauteur=5.4)
    else:
        png_val = None
    poids = {"fort": 3, "moyen": 2, "faible": 1}
    pts = []
    for sens_txt, cle in (("Hausse", "haussiers"), ("Baisse", "baissiers")):
        for p in sorted(bloc.get(cle) or [], key=lambda p: -poids.get(str(p.get("poids", "")).lower(), 0)):
            pts.append(p | {"_sens": sens_txt})
    h, b, penche = solde
    sens = {1: "court terme haussier (+1)", -1: "court terme baissier (−1)", 0: "court terme équilibré (0)"}[penche]
    try:
        fs = int(bloc.get("fond_score"))
        fond_txt = f"{niveaux[fs]} ({fs:+d})".replace("(+0)", "(0)")
    except (TypeError, ValueError, KeyError):
        fond_txt = "?"

    for k in (1.0, 0.92, 0.85, 0.78, 0.72, 0.67, 0.62):
        pl = Planche(f"{dev} · {NOMS_DEVISES.get(dev, '')} · daily fondamental",
                     f"{horo}" + (f" · {statut}" if statut else "") + " · horizon 7 à 14 jours", pied,
                     taille=A4, k=k, marge=70)
        # Biais en haut à droite
        x = pl.L - pl.M - pl.t(470)
        pl.badge(x, pl.t(40), f"{bloc.get('niveau', '?')}", fond=GRIS_BIAIS[score],
                 couleur=BLANC if abs(score) >= 1 else NOIR, taille=30)
        pl.d.text((x, pl.t(40) + pl.t(56)), f"depuis le {nettoyer(bloc.get('depuis'))} · fond {fond_txt}",
                  font=pl.f(18), fill=GRIS_TEXTE)
        pl.section_titre("Synthèse et décision")
        pl.champs([("Lecture", bloc.get("resume")), ("Fond (1-3 mois)", bloc.get("fond")),
                   ("Réaction du marché", bloc.get("reaction")), ("Changement", bloc.get("changement")),
                   ("Nouveau", bloc.get("nouveau")),
                   ("Calcul", f"fond {fond_txt} · facteurs haussiers {h} pts, baissiers {b} pts (fort 3, moyen 2, "
                              f"faible 1, plafond 3 par canal) → {sens} → {bloc.get('niveau')}"),
                   ("Maintien", bloc.get("maintien")),
                   ("Pas plus haut", bloc.get("pas_plus_haut")), ("Pas plus bas", bloc.get("pas_plus_bas"))],
                  taille=21, larg_label=250)
        drivers = bloc.get("drivers") or []
        if drivers:
            pl.section_titre("Moteurs actuels")
            pl.tableau(["Moteur", "Lien", "Preuve", "Pourquoi il domine"],
                       [[nettoyer(d.get("nom")), str(d.get("force", "")).lower(), nettoyer(d.get("preuve")),
                         nettoyer(d.get("pourquoi"))] for d in drivers], [2.2, 0.8, 3.6, 3.4], taille=18)
        if pts:
            pl.section_titre("Facteurs")
            pl.tableau(["Sens", "Facteur et fait", "Mécanisme", "Déjà pricé → reste à jouer", "Poids", "Éch.", "Source"],
                       [[p["_sens"], f"{nettoyer(p.get('titre') or p.get('point'))} : {nettoyer(p.get('fait'))}",
                         nettoyer(p.get("mecanisme")),
                         " → ".join(x for x in (nettoyer(p.get("deja_price")), nettoyer(p.get("reste"))) if x),
                         str(p.get("poids", "")).capitalize(), _date_courte(p.get("quand")),
                         f"{_src(p)} ({_date_courte(p.get('date'))})"] for p in pts],
                       [0.9, 3.6, 2.6, 3.1, 0.9, 0.8, 1.7], taille=17)
        if png_taux or png_val:
            pl.section_titre("Anticipations de taux · valorisation")
            if bloc.get("taux_ligne"):
                pl.paragraphe(bloc["taux_ligne"], taille=18, ecart=4)
            pl.images_cote([png_taux, png_val], hauteur=pl.t(560))
            if valeur:
                hist = valeur.get("historique") or {}
                pl.tableau([f"Cours ({_date_courte(valeur.get('date'))})" if valeur.get("date") else "Cours",
                            "Juste valeur", "Écart", "z", "R²", "Lecture", "Fermeture en 10 j",
                            "Mouvement moyen"],
                           [[f"{valeur['cours']}".replace(".", ","), f"{valeur['juste_valeur']}".replace(".", ","),
                             _sg(valeur.get("ecart_paire_pct", valeur["ecart_pct"])) + " %",
                             _sg(valeur.get("z_paire", valeur["z"])), f"{valeur['r2']:.2f}".replace(".", ","),
                             valeur.get("lecture", ""),
                             f"{hist.get('ecart_reduit_de_moitie_pct')} % ({hist.get('episodes')} cas)"
                             if hist.get("episodes") else "aucun cas",
                             f"{_sg(hist['mouvement_moyen_pct'])} %" if hist.get("mouvement_moyen_pct") is not None else "—"]],
                           [1.1, 1.2, 0.9, 0.7, 0.6, 2.6, 1.5, 1.3], taille=17, gras_col0=False)
            elif dev == "USD" and valeurs_toutes:
                pl.tableau(["Paire", "Cours", "Juste valeur", "Écart", "z", "Lecture"],
                           [[l["paire"], f"{l['cours']}".replace(".", ","), f"{l['juste_valeur']}".replace(".", ","),
                             _sg(l.get("ecart_paire_pct", 0)) + " %", _sg(l.get("z_paire", 0)), l.get("lecture", "")]
                            for l in valeurs_toutes.values()], [1, 1, 1.1, 0.9, 0.7, 3], taille=17)
        ev = evenements_depuis(bloc.get("agenda") or bloc.get("a_venir") or [])
        if ev:
            pl.section_titre("Calendrier · 14 prochains jours")
            pl.tableau(["Date et heure", "Événement", "Attendu", "Enjeu"], ev, [1.8, 3.4, 1.6, 4.2], taille=17)
        if len(pl.images) == 1:
            break
    return pl.finir()


def pdf(images, qualite=85):
    """Assemble des pages (images PIL) en un PDF."""
    if not images:
        return None
    b = io.BytesIO()
    images[0].save(b, format="PDF", save_all=True, append_images=images[1:], resolution=200, quality=qualite)
    return b.getvalue()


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
    imgs = en_png(pl.finir())
    imgs.append(graphe_biais(scores, niveaux))
    return imgs


def diapo_table_simple(titre, sous_titre, entetes, lignes, largeurs, pied=""):
    pl = Planche(titre, sous_titre, pied)
    pl.tableau(entetes, lignes, largeurs, taille=21)
    return en_png(pl.finir())


def diapo_texte(titre, sous_titre, texte, pied=""):
    """Secours quand le bloc n'est pas structuré : le texte, mis en page."""
    pl = Planche(titre, sous_titre, pied)
    propre = re.sub(r"```\w*", "", str(texte or ""))
    for para in [p for p in propre.split("\n") if p.strip()]:
        pl.paragraphe(para, taille=22, ecart=4)
    return en_png(pl.finir())


def diapo_themes(themes, horo):
    """Salon global : un thème par carte (titre, faits, devises concernées, ce qui change)."""
    pl = Planche("Thèmes du marché", f"Mis à jour {horo}", "Thèmes qui touchent plusieurs devises")
    for i, t in enumerate(themes, 1):
        pl.carte(i, nettoyer(t.get("titre")), [nettoyer(t.get("devises", ""))],
                 [("Faits", t.get("faits")), ("Effet sur les devises", t.get("effet")),
                  ("Ce qui a changé", t.get("change")), ("Source", t.get("source"))])
    return en_png(pl.finir())
