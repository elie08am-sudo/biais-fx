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
      "fond_score": 0,
      "depuis": "05/12",
      "resume": "La livre attend trois chiffres (PIB vendredi, emploi mardi, inflation mercredi) qui décideront si la BoE confirme le 17/12 les hausses de 2027 que le marché price déjà, ou s'il faudra les retirer.",
      "fond": "neutre · la BoE monte, mais le marché attend déjà plus de hausses en 2027 qu'elle n'en annonce",
      "reaction": "",
      "changement": "",
      "nouveau": "",
      "maintien": "",
      "drivers": [
        {
          "nom": "Écart de taux à 2 ans avec les États-Unis",
          "force": "fort",
          "depuis": "20/11",
          "preuve": "sur 20 jours, les variations du GBP/USD suivent celles de l'écart de taux à 2 ans (corrélation 0,68) ; la livre a perdu 1,2 % quand l'écart a reculé de 15 pb",
          "source": "calcul du bot (valeur.py)",
          "pourquoi": "avant la BoE du 17/12, le marché ajuste chaque jour ce qu'il attend de la BoE et de la Fed : c'est ce qui déplace les taux courts, donc la livre"
        }
      ],
      "haussiers": [
        {
          "titre": "L'inflation des services reste au-dessus de ce que prévoit la BoE",
          "fait": "4,9 % sur un an en octobre, contre 4,7 % attendu et 4,6 % prévu par la BoE dans son rapport de novembre",
          "mecanisme": "c'est le chiffre que le comité cite pour justifier de continuer à monter : s'il ne baisse pas, la BoE doit confirmer les hausses de 2027",
          "deja_price": "le marché price environ 60 pb de hausses d'ici fin 2027",
          "reste": "un chiffre de novembre encore à 4,9 % ou plus mercredi 16/12 ferait monter ce que price le marché pour 2027 ; un chiffre sous 4,6 % ferait l'inverse",
          "type": "donnee",
          "quand": "2026-12-16",
          "poids": "moyen",
          "source": "ONS",
          "lien": "https://…",
          "date": "2026-11-18"
        }
      ],
      "baissiers": [
        {
          "titre": "Le marché attend plus de hausses en 2027 que la BoE n'en annonce",
          "fait": "environ 60 pb pricés d'ici fin 2027, contre une trajectoire plus basse dans les projections de la BoE de novembre",
          "mecanisme": "si la BoE ne valide pas ce surplus le 17/12, les taux courts britanniques baissent, et la livre avec",
          "deja_price": "la hausse du 17/12 est attendue à 85 %",
          "reste": "la décision du 17/12 elle-même : à 85 %, une hausse ne surprend qu'un peu (15 % à jouer), une pause surprendrait beaucoup (85 %). Le message sur 2027 compte plus que la décision",
          "type": "prix_marche",
          "quand": "2026-12-17",
          "poids": "fort",
          "source": "BoE, Rapport sur la politique monétaire ; rateprobability.com",
          "lien": "https://…",
          "date": "2026-12-09"
        }
      ],
      "neutres": [
        {
          "titre": "Plafond Ofgem : factures d'énergie +26 % au 1er janvier",
          "type": "matieres_premieres",
          "pourquoi": "annoncé le 25/11, déjà digéré ; il passera par l'inflation de janvier, donc par le fond",
          "source": "Ofgem",
          "lien": "https://…",
          "date": "2026-11-25"
        },
        {
          "titre": "Investec et Pantheon attendent une hausse en décembre",
          "type": "avis",
          "pourquoi": "opinion seule : elle n'apporte aucun fait que le marché ne connaît pas",
          "source": "Investec, Pantheon",
          "lien": "https://…",
          "date": "2026-12-08"
        }
      ],
      "pas_plus_haut": "le seul soutien net, l'inflation des services, sera testé mercredi ; tant qu'il n'est pas confirmé, il ne pèse pas plus que le risque de déception de la BoE.",
      "pas_plus_bas": "aucune donnée récente ne montre que la BoE va freiner : le risque de déception est réel, mais il n'est pas encore là.",
      "taux_ligne": "BoE 17/12 · hausse 25 pb : 85 % · rateprobability.com, 10/12",
      "a_venir": "ven. 11/12 08:00 PIB d'octobre (attendu +0,1 %) · mar. 15/12 08:00 emploi · mer. 16/12 08:00 inflation · jeu. 17/12 13:00 BoE",
      "objections": [
        {
          "question": "La BoE monte ses taux, donc la livre doit monter",
          "reponse": "la hausse est attendue à 85 % : elle ne surprendra qu'un peu. Ce qui fera bouger la livre, c'est ce que la BoE dira pour 2027, alors que le marché attend déjà plus qu'elle.",
          "source": "rateprobability.com",
          "lien": "https://…"
        },
        {
          "question": "Investec et Pantheon sont acheteurs de livre",
          "reponse": "leur argument, une hausse en décembre, est déjà dans les prix ; aucun des deux n'avance un fait nouveau.",
          "source": "rateprobability.com",
          "lien": "https://…"
        }
      ],
      "verification": "",
      "taux": {
        "banque": "BoE",
        "reunion": "17 déc. 2026",
        "reunion_iso": "2026-12-17",
        "source": "rateprobability.com, 10/12",
        "titre_axe": "Taux directeur après la réunion",
        "dates_iso": {},
        "issues": [
          {
            "issue": "4,00 % (statu quo)",
            "actuel": 15.0
          },
          {
            "issue": "4,25 % (hausse)",
            "actuel": 85.0
          }
        ]
      }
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

Le script les fabrique tous dans le même style : fond blanc, niveaux de gris, titre à gauche ; pour comparer dans le temps, noir = actuel, puis de plus en plus clair (veille, semaine, mois), comme le graphique de CME FedWatch. Les probabilités sont toujours sur une échelle de 0 à 100 %. Tu fournis seulement les chiffres. Graphiques publiés : biais et performance (#tableau) ; dans chaque salon de devise, probabilités de taux et cours contre juste valeur ; dans #taux, toutes les probabilités et le pricé à 6 mois ; positionnement. Aucun graphique des avis.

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

## Le salon d'une devise : un biais qu'on peut défendre point par point

**Chaque passage publie de nouveaux messages** (les anciens restent : l'historique se lit en remontant). **Tu n'écris pas le message toi-même** : tu remplis les champs du bloc `devises.<DEV>` (schéma ci-dessus) et le script fabrique, dans cet ordre :

1. **En-tête** : pastille, biais, depuis quand, mise à jour, `resume`, `fond`, et `reaction`, `changement`, `nouveau` s'ils sont remplis.
2. **🧭 Ce qui fait bouger la devise en ce moment** : chaque `driver` avec sa **preuve** (chiffrée : corrélation de `moteurs` ou de `valeur.py`, mouvement du prix face au mouvement du moteur, réaction à un événement) et **pourquoi il domine maintenant**.
3. **🟢 Ce qui pousse à la hausse** puis **🔴 Ce qui pousse à la baisse** : chaque point est développé :
```
**1. <titre>** · Moyen · 📅 16/12
> **Fait :** <le chiffre, son consensus, sa date> · [Source](<lien>)
> **Pourquoi ça pousse :** <le mécanisme : ce que ça change pour la banque centrale, le pricing, les flux>
> **Déjà dans les prix :** <ce que le marché attend déjà sur ce sujet, chiffré>
> **Ce qui reste à jouer :** <ce qui surprendrait encore, dans quel sens, à quel rendez-vous>
```
4. **⚪ Ce qui compte peu, et pourquoi**.
5. **⚖️ Pourquoi « <biais> »** : le calcul (fond ± un cran selon le solde des poids), puis `pas_plus_haut` et `pas_plus_bas`.
6. **📊 Taux** : `taux_ligne`, avec **le graphique des probabilités juste en dessous** (actuel, veille, semaine, mois ; actuel seul tant que l'historique est vide).
7. **📐 Valeur** : construit par le script à partir de `scripts/valeur.py` (cours, juste valeur, écart, z, écart de taux et cours sur 20 jours), avec le graphique cours contre juste valeur. Rien à remplir. Le salon USD reçoit la ligne de chaque devise vue du dollar.
8. **📅 À venir**, **❓ Si on te dit…**, vérification incomplète éventuelle.

**Règles** (le script refuse la publication, code 3, si l'une manque) :
- `drivers` : 1 à 3, avec `nom`, `force` (fort, moyen, faible), `preuve`, `pourquoi`, `source` (« calcul du bot (moteurs) » est une source valable pour un chiffre de script) ;
- **un point = un fait, pas une opinion.** « Investec voit des hausses », « selon MUFG » : refusé. Quand un analyste avance un fait, va chercher ce fait à sa source, vérifie-le, et écris-le avec cette source. Si l'analyste n'avance aucun fait nouveau, son avis va dans « compte peu » (« opinion seule ») ou sert à une objection ;
- un seul fait par point ; `titre` court ; `fait` chiffré, avec le consensus quand il y en a un ;
- `type` : `banque_centrale`, `donnee`, `prix_marche`, `positionnement`, `politique`, `matieres_premieres`, `risque`, `flux` ou `valorisation` (jamais « fort ») ; `avis` seulement dans « neutres » ;
- `mecanisme` toujours ; `deja_price` et `reste` obligatoires pour un point fort ou moyen ;
- `quand` (AAAA-MM-JJ) : le jour où le fait agit ; **un point fort ou moyen agit entre 7 jours avant et 14 jours après aujourd'hui** ;
- **« déjà dans les prix » n'est accepté dans « compte peu » qu'à 90 % ou plus.** En dessous, il reste quelque chose à jouer (voir `METHODE.md`, section 2) : fais-en un point avec `reste` ;
- `fond_score` : le score du fond dans `etat.json`. **Le script calcule le biais** (fond ± un cran si le solde des poids atteint ±3). Si ton biais diffère, corrige les poids ; seule exception, une règle de stabilité écrite dans `maintien` ;
- `reaction` : obligatoire dans les 2 jours qui suivent une décision de **sa** banque centrale ou une donnée majeure (CONSIGNE, étape 7 E) ;
- au moins un point haussier, un baissier, un « compte peu », et 2 objections avec réponse sourcée.

`taux` : la prochaine réunion de **sa** banque centrale, une entrée par issue rangée du taux le plus bas au plus haut, comme FedWatch. Écris les issues et `reunion_iso` **exactement de la même façon d'un passage à l'autre** : c'est ce qui permet au script de retrouver les valeurs passées. Tu donnes `actuel`. Donne `1j`, `1s`, `1m` et `dates_iso` quand la source les affiche (FedWatch) ; sinon le script les complète avec `taux.csv` et marque « presse ≈ » ce qui vient d'un article. Le même graphique est repris dans `#taux`.

Les avis d'analystes ne sont pas affichés (ni ligne, ni graphique) : ils servent à ton raisonnement et aux objections, et restent dans `avis.csv`.

## Le salon #taux

Le tableau de toutes les banques (bloc de code), le graphique « pricé 6 mois : il y a 7 jours contre maintenant », et le graphique de probabilités de chaque banque centrale (repris des blocs des devises). Il peut être rafraîchi à la demande (CONSIGNE, mode TAUX).

## Les alertes

Une alerte par devise qui **change de camp** (haussier, neutre, baissier) :
`🚨 **ALERTE BIAIS FX** | \`<DEV>\` passe de <ancien> à <nouveau> · <raison en dix mots au plus>`

Un changement de degré dans le même camp (par exemple Faiblement haussier → Haussier) met à jour le tableau et le salon, sans alerte.
