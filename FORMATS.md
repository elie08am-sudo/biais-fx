# FORMATS : ce que tu écris dans `sortie/publication.json`

Le script `scripts/publier.py` lit ce fichier et fait tout l'envoi : mention du rôle, graphiques, suppression de l'ancien message. **Toi, tu écris seulement les textes et les chiffres sourcés.** N'écris jamais d'adresse de webhook ni de `<@&…>` : le script ajoute la mention lui-même quand `mention` vaut `true`.

## Règles communes

- 2000 caractères au plus par texte (le script coupe au-delà, mais c'est laid : reste court).
- Liens masqués au nom de la source, avec l'adresse entre chevrons : `[ING](<https://…>)`. Jamais d'adresse longue en clair.
- Lignes courtes, phrases simples. Les lignes facultatives disparaissent quand elles ne servent pas.
- Heures à l'heure de Paris, dates au format `lun. 07/12`.

## Quand mentionner @Trader-Fonda (`mention: true`)

| Salon | Mention |
|---|---|
| `alertes` | toujours (le script la met d'office) |
| `tableau` | toujours |
| `global` | seulement si un thème nouveau et majeur apparaît (krach, guerre, choc politique, surprise d'une grande banque centrale) |
| salon d'une devise | seulement si son biais change, ou si un fait nouveau et important la concerne |
| `taux` | seulement si la probabilité de l'issue la plus probable d'une prochaine réunion a bougé de 15 points ou plus depuis le passage précédent |
| `agenda` | le matin en semaine, seulement s'il y a un rendez-vous majeur dans la journée ; le dimanche soir |
| `positionnement` | seulement si une devise entre dans une zone extrême (centile au-dessus de 90 ou sous 10) |

Sans mention, le message est envoyé en silencieux.

## Les affirmations (relecture obligatoire)

Le bloc `global` contient une liste `affirmations` : chaque affirmation de marché du message, avec sa source et la date de la source. Le script refuse de publier si un élément n'a pas de `source` ou de `date`. Cette liste n'est pas publiée. Les blocs des devises n'en ont pas : leurs points portent eux-mêmes source et date.

```json
"affirmations": [
  {"texte": "hausse de la BoE le 17/12 pricée à 84 %", "source": "rateprobability.com", "date": "2026-12-07"},
  {"texte": "PMI services 53,3 contre 52,0 attendu", "source": "S&P Global via investingLive, <lien>", "date": "2026-12-03"}
]
```

## Le schéma complet

Les blocs absents ne sont pas publiés (par exemple `agenda` le soir, `positionnement` hors samedi, `performance` hors samedi matin). Le fichier est remplacé à chaque passage.

~~~json
{
  "horodatage_court": "lun. 07/12 22:17",
  "statut_marche": "marchés ouverts",

  "alertes": [
    "🚨 **ALERTE BIAIS FX** | `GBP` passe de Neutre à Faiblement haussier · PIB d'octobre nettement au-dessus des attentes"
  ],

  "global": {
    "mention": false,
    "texte": "**Thèmes du moment** · mar. 08/12 07:17\n1. **Fed mercredi** : hausse attendue, mais l'emploi faible et les révisions font douter de la suite.\n2. **Puces et Taïwan** : …\n**Ce qui a changé depuis hier :** …",
    "affirmations": [{"texte": "…", "source": "…", "date": "…"}]
  },

  "tableau": {
    "mention": true,
    "texte": "Biais FX 7-14 j\nMis à jour : lun. 07/12 22:17 · marchés ouverts\nDevise | Biais               | Depuis | Prochain rendez-vous\nUSD    | Neutre              | 05/12  | ! mer 09/12 20:00 Fed\n…\nVérification : complète\nFiabilité non démontrée.",
    "biais": {"USD": 0, "EUR": -1, "GBP": 0, "JPY": 2, "CHF": 0, "CAD": 1, "AUD": -1, "NZD": -1}
  },

  "devises": {
    "GBP": {
      "mention": false,
      "niveau": "Neutre",
      "depuis": "05/12",
      "resume": "La hausse de la BoE est déjà presque entièrement attendue : une bonne nouvelle ne ferait pas beaucoup monter la livre, une déception la ferait baisser.",
      "fond": "neutre · la BoE monte, mais le marché attend déjà plus de hausses que ce qu'elle annonce",
      "moteur": "attentes sur la Banque d'Angleterre · lien moyen",
      "changement": "",
      "nouveau": "PMI services au-dessus des attentes · [S&P Global](<https://…>)",
      "haussiers": [
        {"point": "La BoE devrait monter ses taux le 17/12", "poids": "moyen", "source": "rateprobability.com", "lien": "https://…", "date": "2026-12-07"},
        {"point": "L'activité dans les services tient bien", "poids": "faible", "source": "S&P Global", "lien": "https://…", "date": "2026-12-03"}
      ],
      "baissiers": [
        {"point": "Le marché attend plus de hausses en 2027 que la BoE n'en annonce : le risque est une déception", "poids": "fort", "source": "BoE, Rapport sur la politique monétaire", "lien": "https://…", "date": "2026-11-05"}
      ],
      "neutres": [
        {"point": "La hausse du 17/12", "pourquoi": "déjà dans les prix à plus de 80 %", "source": "rateprobability.com", "lien": "https://…", "date": "2026-12-07"}
      ],
      "pas_plus_haut": "la hausse est déjà payée ; il faudrait que la BoE promette plus que ce que le marché attend déjà.",
      "pas_plus_bas": "la BoE monte encore et aucune donnée ne montre pour l'instant qu'elle va freiner.",
      "changerait": {"hausse": "PIB de vendredi nettement au-dessus des attentes, ou BoE qui annonce d'autres hausses", "baisse": "PIB faible, ou BoE qui laisse entendre une pause en 2027"},
      "taux_ligne": "BoE 17/12 · hausse : 84 % (1 j 83 % · 1 sem. 80 %)",
      "a_venir": "ven. 11/12 08:00 PIB d'octobre · jeu. 17/12 13:00 BoE",
      "avis_ligne": "2 haussiers · 4 neutres · 0 baissier · [Investec](<https://…>) · [ING](<https://…>)",
      "objections": [
        {"question": "La BoE peut être encore plus dure en 2027", "reponse": "c'est possible, mais le marché attend déjà plus de hausses que la BoE n'en annonce : il faudrait qu'elle dépasse ce surplus pour que la livre monte.", "source": "BoE, Rapport sur la politique monétaire", "lien": "https://…"},
        {"question": "La BoE monte ses taux, donc la livre doit monter", "reponse": "une hausse attendue à plus de 80 % ne surprend personne ; une devise bouge sur ce qui n'est pas encore attendu.", "source": "Fed, IFDP 2017", "lien": "https://…"}
      ],
      "verification": "",
      "taux": {
        "banque": "BoE",
        "reunion": "17 déc. 2026",
        "reunion_iso": "2026-12-17",
        "source": "rateprobability.com, 08/12",
        "titre_axe": "Taux directeur après la réunion",
        "dates": {},
        "dates_iso": {},
        "issues": [
          {"issue": "4,00 % (statu quo)", "actuel": 15.9},
          {"issue": "4,25 % (hausse)", "actuel": 84.1}
        ]
      },
      "avis": {"haussiers": 2, "neutres": 4, "baissiers": 0, "organisations": 6}
    }
  },

  "taux": {
    "mention": false,
    "texte": "```\nBanque | Réunion | Issue la plus probable | Proba | 24 h  | 7 j   | Pricé 6 mois\nFed    | 09/12   | hausse 25 pb           | 95 %  | +1 pt | +3 pts| +25 pb\n…\n```\nLa BoC a le plus bougé cette semaine : …",
    "chemin": [
      {"banque": "Fed", "il_y_a_7j": 20, "maintenant": 25},
      {"banque": "RBA", "il_y_a_7j": -1, "maintenant": -2}
    ]
  },

  "agenda": {
    "mention": true,
    "texte": "**Aujourd'hui, mer. 09/12**\n20:00 · USD · Décision de la Fed · attendu : hausse à … · une surprise = statu quo\n…"
  },

  "positionnement": {
    "mention": false,
    "date": "2026-12-01",
    "texte": "```\nDevise | Net % OI | 1 sem. | Centile 3 ans\nEUR    | +12,3    | -1,2   | 92 (extrême)\n…\n```\nLes fonds sont très acheteurs d'euros : une mauvaise surprise européenne pourrait provoquer des ventes rapides.",
    "lignes": [
      {"devise": "EUR", "net_pct_oi": 12.3, "var_1sem": -1.2, "centile_3ans": 92}
    ]
  },

  "performance": {
    "semaine": "2026-S49",
    "lignes": [
      {"devise": "USD", "biais_debut": "0", "variation": 0.43}
    ]
  }
}
~~~

Notes :
- `tableau.biais` : scores de -3 à +3, utilisés pour l'image.
- `devises.<DEV>` : détail des champs dans « Le salon d'une devise » plus bas.
- `devises.<DEV>.avis` : décomptes des 7 derniers jours. Omets le bloc s'il n'y a aucun avis.
- `positionnement.lignes` et `performance` : recopie tels quels les résultats JSON de `donnees.py cftc` et `donnees.py performance`.

## Les graphiques

Le script les fabrique tous dans le même style : fond clair, grille pointillée, titre à gauche, et dégradé de bleus pour comparer dans le temps (foncé = actuel, plus clair = plus ancien), comme le graphique de CME FedWatch. Les probabilités sont toujours sur une échelle de 0 à 100 %. Tu fournis seulement les chiffres.

## Le tableau (bloc de code)

Garde ce format, l'utilisateur l'aime :
```
Biais FX 7-14 j
Mis à jour : <jour date heure> · <statut du marché>
Devise | Biais               | Fond     | Depuis | Prochain rendez-vous
USD    | Neutre              | neutre   | 05/12  | ! mer 09/12 20:00 Fed
EUR    | Faiblement baissier | baissier | 05/12  | jeu 17/12 14:15 BCE
… (ordre fixe : USD, EUR, GBP, JPY, CHF, CAD, AUD, NZD)
Vérification : complète  (ou : incomplète pour EUR, NZD)
Fiabilité non démontrée.
```
« ! » devant un rendez-vous majeur dans les 48 h. Aucune justification.

## Le salon d'une devise : des points, pour pouvoir défendre le biais

**Tu n'écris plus le message toi-même.** Tu remplis les champs du bloc `devises.<DEV>` (schéma ci-dessus) et le script fabrique deux messages, toujours dans le même ordre, coupés automatiquement sous la limite de Discord :

```
⚪ **GBP · Neutre** · depuis le 05/12
-# Mis à jour mar. 08/12 07:17 · marchés ouverts
**En bref :** <resume>
**Fond (1-3 mois) :** <fond>
**Moteur du moment :** <moteur>
**Changé :** … · **Nouveau :** …          (seulement s'ils sont remplis)

🟢 **Ce qui pousse à la hausse**
• **Fort** · <point> · [Source](<lien>)      (rangés du plus fort au plus faible)
🔴 **Ce qui pousse à la baisse**
• **Moyen** · <point> · [Source](<lien>)
⚪ **Ce qui compte peu, et pourquoi**
• <point> → *<pourquoi>* · [Source](<lien>)

⚖️ **Pourquoi « Neutre »**
• **Pas plus haut :** <pas_plus_haut>
• **Pas plus bas :** <pas_plus_bas>
🔁 **Ce qui ferait changer**
• **Vers la hausse :** … · **Vers la baisse :** …
```
puis
```
📊 **GBP · chiffres et réponses**          (+ graphiques des taux et des avis)
**Taux :** … · **À venir :** … · **Avis :** …
❓ **Si on te dit…**
> « <objection> »
→ <réponse> · [Source](<lien>)
-# Vérification incomplète : …              (seulement si remplie)
```

Le but : que l'utilisateur puisse répondre à quelqu'un qui conteste le biais. Chaque champ doit donc être compréhensible seul, par un débutant.

**Règles des points** (le script refuse la publication, code 3, si l'une manque) :
- au moins **un point haussier, un point baissier et un point qui compte peu**. Il y en a toujours un : cherche-le. Trois à cinq par catégorie au plus ;
- chaque point : une phrase simple, un fait et son effet sur la devise, `source`, `lien` si possible, `date` de la source (AAAA-MM-JJ) ;
- **un chiffre au plus par point**, seulement si le chiffre est l'argument (« hausse déjà attendue à 84 % ») ;
- `poids` des points haussiers et baissiers : `fort`, `moyen` ou `faible`, selon la grille de `METHODE.md` (section 4 bis) ;
- `pourquoi` des points qui comptent peu : une des raisons de `METHODE.md` (section 4 bis), dite simplement ;
- `pas_plus_haut` et `pas_plus_bas` : la raison précise pour laquelle le biais n'est pas un cran au-dessus ni un cran en dessous. Si le biais est déjà au maximum (Fortement haussier ou baissier), dis-le ;
- `changerait` : le fait concret, daté si possible, qui ferait monter ou baisser le biais ;
- `objections` : **au moins 2**, les questions qu'un ami ou un trader poserait vraiment pour contester le biais (voir CONSIGNE, étape 7 D). Réponse en une ou deux phrases, qui commence par le fait, avec sa source ;
- pas de lien en clair : le script fabrique les liens masqués à partir de `source` et `lien`.

**Pas de liste `affirmations`** pour un bloc de devise : les points et les objections en tiennent lieu. Toute affirmation de `resume`, `fond`, `nouveau` ou `changement` doit reprendre un point déjà sourcé.

`taux` : la prochaine réunion de **sa** banque centrale, une entrée par issue rangée du taux le plus bas au plus haut, comme FedWatch. Écris toujours les issues et `reunion_iso` **exactement de la même façon d'un passage à l'autre** : c'est ce qui permet au script de retrouver les valeurs passées. Tu donnes `actuel`. Donne `1j`, `1s`, `1m` et `dates_iso` (AAAA-MM-JJ) seulement quand la source les affiche (FedWatch) ; sinon laisse-les absents : **le script les complète lui-même avec `taux.csv`** et marque « presse ≈ » ce qui vient d'un article.

Ancien format : un bloc avec seulement `texte` et `affirmations` est encore accepté, mais ne l'utilise plus.

Avis : trois liens au plus dans `avis_ligne`, dont au moins un avis contraire au biais s'il existe ; si le biais va contre la majorité des avis, fais-en une objection.

## Les alertes

Une alerte par devise qui **change de camp** (haussier, neutre, baissier) :
`🚨 **ALERTE BIAIS FX** | \`<DEV>\` passe de <ancien> à <nouveau> · <raison en dix mots au plus>`

Un changement de degré dans le même camp (par exemple Faiblement haussier → Haussier) met à jour le tableau et le salon, sans alerte.
