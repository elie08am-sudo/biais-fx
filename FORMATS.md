# FORMATS : ce que tu écris dans `sortie/publication.json`

Le script `scripts/publier.py` lit ce fichier et fait tout l'envoi : mention du rôle, **diapos** (images de texte mis en page, tableaux et graphiques), nouveaux messages à chaque passage. **Toi, tu écris seulement les textes et les chiffres sourcés, champ par champ.** N'écris jamais d'adresse de webhook ni de `<@&…>` : le script ajoute la mention lui-même quand `mention` vaut `true`.

## Règles communes

- **Registre professionnel**, comme une note de recherche : phrases impersonnelles, jamais de « tu » ni de « vous », pas de ton pédagogique (« ce qui veut dire que… », « en clair… »). Précis, factuel, complet.
- Chaque champ est un texte court et autonome : il s'affiche dans une case de diapo. Pas de mise en forme Discord (gras, listes) dans les champs : le script s'en charge.
- Chiffres avec leur unité et leur référence (« 4,9 % sur un an, consensus 4,7 % »), dates au format `ven. 11/12` ou `11/12`, heures de Paris.
- Les champs facultatifs vides disparaissent.
- Si `matplotlib` n'a pas pu être installé, le script revient aux anciens messages texte et le signale.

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
    "themes": [
      {
        "titre": "Les banques centrales montent ensemble",
        "devises": "USD, CAD, NZD",
        "faits": "La Fed, la BoC et la RBNZ ont relevé leurs taux le 09/12 ; la Fed prévoit deux hausses en 2027 (médiane relevée de 4,1 % à 4,6 %).",
        "effet": "Aucune de ces devises ne prend d'avance par les taux : ce sont les messages sur 2027 qui les départagent.",
        "change": "Depuis hier : la probabilité d'une hausse de la Fed en janvier est passée de 71 % à 77 % (CME FedWatch).",
        "source": "Fed, BoC, RBNZ, CME FedWatch"
      }
    ],
    "affirmations": [
      {
        "texte": "…",
        "source": "…",
        "date": "2026-12-09"
      }
    ]
  },
  "tableau": {
    "mention": true,
    "lignes": [
      {
        "devise": "USD",
        "biais": "Neutre",
        "fond": "Neutre",
        "depuis": "05/12",
        "moteur": "Anticipations de la Fed pour janvier",
        "prochain": "jeu. 10/12 14:30 inflation"
      },
      {
        "devise": "EUR",
        "biais": "Faiblement baissier",
        "fond": "Faiblement baissier",
        "depuis": "05/12",
        "moteur": "Écart de taux à 2 ans",
        "prochain": "jeu. 17/12 14:15 BCE"
      }
    ],
    "biais": {
      "USD": 0,
      "EUR": -1,
      "GBP": 0,
      "JPY": 2,
      "CHF": 0,
      "CAD": 0,
      "AUD": -1,
      "NZD": -1
    },
    "fiabilite": "Historique : 6 semaines · biais dans le bon sens 4 fois sur 6 · référence naïve 3 sur 6 · échantillon trop court pour conclure"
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
          "date": "2026-11-18",
          "canal": "anticipations BoE pour 2027"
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
          "date": "2026-12-09",
          "canal": "anticipations BoE pour 2027"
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
        ],
        "date_cotation": "2026-12-10"
      },
      "agenda": [
        {
          "quand": "ven. 11/12 08:00",
          "evenement": "PIB d'octobre",
          "attendu": "+0,1 %",
          "enjeu": "croissance avant la BoE"
        },
        {
          "quand": "mer. 16/12 08:00",
          "evenement": "Inflation de novembre (services)",
          "attendu": "4,8 %",
          "enjeu": "principal test des hausses de 2027"
        },
        {
          "quand": "jeu. 17/12 13:00",
          "evenement": "Décision de la BoE",
          "attendu": "hausse 25 pb (85 %)",
          "enjeu": "message sur 2027 et répartition des votes"
        }
      ]
    }
  },
  "taux": {
    "mention": false,
    "lignes": [
      {
        "banque": "Fed",
        "reunion": "27/01",
        "issue": "hausse 25 pb",
        "probabilite": "77 %",
        "variation_1j": "+6 pts",
        "price_6m": "+45 pb",
        "source": "CME FedWatch, 10/12"
      },
      {
        "banque": "BoE",
        "reunion": "17/12",
        "issue": "hausse 25 pb",
        "probabilite": "85 %",
        "variation_1j": "+1 pt",
        "price_6m": "+40 pb",
        "source": "rateprobability.com, 10/12"
      }
    ],
    "chemin": [
      {
        "banque": "Fed",
        "il_y_a_7j": 40,
        "maintenant": 45
      },
      {
        "banque": "BoE",
        "il_y_a_7j": 35,
        "maintenant": 40
      }
    ]
  },
  "agenda": {
    "mention": true,
    "evenements": [
      {
        "quand": "jeu. 10/12 14:30",
        "devise": "USD",
        "evenement": "Inflation de novembre (sous-jacente, sur un mois)",
        "attendu": "+0,2 %",
        "precedent": "+0,3 %",
        "enjeu": "au-dessus : renforce la hausse de janvier ; en dessous : la fragilise"
      }
    ]
  },
  "positionnement": {
    "mention": false,
    "date": "2026-12-08",
    "lignes": [
      {
        "devise": "EUR",
        "net_pct_oi": 12.3,
        "var_1sem": -1.2,
        "centile_3ans": 92
      }
    ]
  },
  "performance": {
    "semaine": "2026-S49",
    "lignes": [
      {
        "devise": "USD",
        "biais_debut": "0",
        "variation": 0.43
      }
    ]
  }
}
~~~

Notes :
- `tableau.biais` : scores de -3 à +3, utilisés pour l'image.
- `devises.<DEV>` : détail des champs dans « Le salon d'une devise » plus bas.
- `positionnement.lignes` et `performance` : recopie tels quels les résultats JSON de `donnees.py cftc` et `donnees.py performance`.

## Les graphiques

Le script les fabrique tous dans le même style : fond blanc, niveaux de gris, titre à gauche ; pour comparer dans le temps, noir = actuel, puis de plus en plus clair (veille, semaine, mois), comme le graphique de CME FedWatch. Les probabilités sont toujours sur une échelle de 0 à 100 %. Tu fournis seulement les chiffres. Graphiques publiés : biais et performance (#tableau) ; dans chaque salon de devise, probabilités de taux et cours contre juste valeur (écarts du dollar pour USD) ; dans #taux, toutes les probabilités et le pricé à 6 mois ; positionnement. Aucun graphique des avis. Les titres, légendes et unités sont faits pour être lus sans explication.

## Le tableau

`tableau.lignes` : une ligne par devise, ordre fixe USD, EUR, GBP, JPY, CHF, CAD, AUD, NZD : `devise`, `biais` (nom exact du degré), `fond` (nom exact du degré), `depuis`, `moteur` (le driver principal en quelques mots), `prochain` (le prochain rendez-vous qui compte, précédé de « ! » s'il tombe dans les 48 h). Aucune justification. Le script en fait une diapo, puis ajoute le graphique des biais et, le samedi, celui de la performance.

`tableau.coherence_panier` (facultatif) : une phrase, seulement si la somme des 8 biais dépasse ±4 et que c'est voulu (par exemple un choc qui frappe toutes les devises sauf une). Sinon, le script refuse : un biais se mesure face aux 7 autres devises, les biais se compensent.

`tableau.fiabilite` : une ligne tirée de `donnees.py bilan`, par exemple « Historique : 6 semaines · biais dans le bon sens 4 fois sur 6 · référence naïve 3 sur 6 · échantillon trop court pour conclure ». Tant qu'il y a moins de 8 semaines : « Historique : N semaines, trop court pour mesurer la réussite ». Plus de « Fiabilité non démontrée » ni de « Vérification : … » dans le tableau : la vérification se note dans le champ `verification` de la devise concernée.

## Le salon #global

`global.themes` : 3 à 5 thèmes qui touchent plusieurs devises. Chacun : `titre`, `devises` (« USD, CAD, NZD »), `faits` (chiffrés, datés), `effet` (sur quelles devises et dans quel sens), `change` (ce qui a changé depuis le passage précédent), `source`. Une diapo, une carte par thème.

## Le salon #agenda

`agenda.evenements` : une ligne par rendez-vous des prochaines 24 h (le matin) ou de la semaine (le dimanche soir) : `quand`, `devise`, `evenement`, `attendu` (consensus Forex Factory ou presse), `precedent`, `enjeu` (ce qu'une surprise changerait, dans les deux sens). Tableau en diapo.

## Le salon d'une devise : un dossier qui justifie le biais point par point

**Chaque passage publie un nouveau message** (les anciens restent : l'historique se lit en remontant) : une ligne de titre et **une page A4** (le « daily » de la devise), que le script remplit dans cet ordre, en réduisant la police si nécessaire pour tout faire tenir sur une page :

1. **En-tête** : biais (étiquette), date de mise en place, fond.
2. **Synthèse et décision** : `resume`, `fond`, `reaction`, `changement`, `nouveau`, le calcul, `maintien`, `pas_plus_haut`, `pas_plus_bas`.
3. **Moteurs actuels** : tableau des `drivers` (moteur, lien, preuve chiffrée, pourquoi il domine).
4. **Facteurs** : un tableau, une ligne par point haussier ou baissier (sens, facteur et fait, mécanisme, déjà pricé → reste à jouer, poids, échéance, source).
5. **Anticipations de taux · valorisation** : `taux_ligne`, le graphique des probabilités et le graphique cours contre juste valeur côte à côte, puis la ligne de données de `valeur.py` (cours, juste valeur, écart, z, R², lecture, taux de fermeture historique, mouvement moyen à 10 jours). Pour USD : l'écart du dollar face à chaque devise.
6. **Calendrier** : `agenda` de la devise.

Les pages des 8 devises sont aussi réunies en un PDF joint au message de `#tableau` (« daily complet »).

**Règles** (le script refuse la publication, code 3, si l'une manque) :
- `drivers` : 1 à 3, avec `nom`, `force` (fort, moyen, faible), `preuve`, `pourquoi`, `source` (« calcul du bot (moteurs) » est une source valable pour un chiffre de script) ;
- **un point = un fait, pas une opinion.** « Investec voit des hausses », « selon MUFG » : refusé. Quand un analyste avance un fait, va chercher ce fait à sa source, vérifie-le, et écris-le avec cette source. Si l'analyste n'avance aucun fait nouveau, son avis ne devient pas un point ;
- un seul fait par point ; `titre` court ; `fait` chiffré, avec le consensus quand il y en a un ;
- `canal` : par quoi le fait agit sur la devise, en quelques mots constants (« anticipations BoJ », « écart de taux avec la Fed », « intervention », « appétit pour le risque », « termes de l'échange »). **Le script plafonne à 3 points le total d'un même canal dans un même sens** : trois données qui renforcent la même hausse de la BoJ comptent comme un fait fort, pas comme trois ;
- `type` : `banque_centrale`, `donnee`, `prix_marche`, `positionnement`, `politique`, `matieres_premieres`, `risque`, `flux` ou `valorisation` (jamais « fort ») ; `avis` seulement dans « neutres » ;
- `mecanisme` toujours ; `deja_price` et `reste` obligatoires pour un point fort ou moyen ;
- `quand` (AAAA-MM-JJ) : le jour où le fait agit ; **un point fort ou moyen agit entre 7 jours avant et 14 jours après aujourd'hui** ;
- **« déjà dans les prix » n'est accepté dans « compte peu » qu'à 90 % ou plus.** En dessous, il reste quelque chose à jouer (voir `METHODE.md`, section 2) : fais-en un point avec `reste` ;
- `fond_score` : le score du fond dans `etat.json`. **Le script calcule le biais** (fond ± un cran si le solde des poids atteint ±3). Si ton biais diffère, corrige les poids ; seule exception, une règle de stabilité écrite dans `maintien` ;
- `reaction` : obligatoire dans les 2 jours qui suivent une décision de **sa** banque centrale ou une donnée majeure (CONSIGNE, étape 7 E) ;
- au moins un point haussier et un point baissier.

`agenda` de la devise : 3 à 6 rendez-vous des 14 prochains jours (`quand`, `evenement`, `attendu`, `enjeu`), affichés en tableau.

`verification` : seulement si un fait important n'a pas pu être confirmé à la source. Écris précisément quoi et comment il a été vérifié à la place : « site de la BoE inaccessible au bot : décision vérifiée par Reuters et la BBC ». Jamais une formule vague.

`objections` et `neutres` : facultatifs et non publiés. Ils restent utiles pour ton raisonnement (avocat du diable) et sont enregistrés dans `arguments.csv`.

`taux.date_cotation` (AAAA-MM-JJ, obligatoire) : le jour où la probabilité a été cotée, d'après la source (pas le jour du passage). Une valeur recopiée d'un article de vendredi garde la date de vendredi : le graphique l'affiche « coté le 11/12 » et ne la compare jamais à elle-même.

`taux` : la prochaine réunion de **sa** banque centrale, une entrée par issue rangée du taux le plus bas au plus haut, comme FedWatch. Écris les issues et `reunion_iso` **exactement de la même façon d'un passage à l'autre** : c'est ce qui permet au script de retrouver les valeurs passées. Tu donnes `actuel`. Donne `1j`, `1s`, `1m` et `dates_iso` quand la source les affiche (FedWatch) ; sinon le script les complète avec `taux.csv` et marque « presse ≈ » ce qui vient d'un article. Le même graphique est repris dans `#taux`.

Les avis d'analystes ne sont pas affichés : ils servent à ton raisonnement et restent dans `avis.csv`.

## Le salon #taux

`taux.lignes` : une ligne par banque : `banque`, `reunion`, `issue` (la plus probable), `probabilite`, `variation_1j`, `price_6m`, `source` (avec la date). Le script publie ce tableau en diapo, le graphique « pricé 6 mois : il y a 7 jours contre maintenant », puis le graphique de probabilités de chaque banque (repris des blocs des devises). Il peut être rafraîchi à la demande (CONSIGNE, mode TAUX).

## Le salon #positionnement

`positionnement` : `date` et `lignes`, recopiées telles quelles de `donnees.py cftc`. Le script fait le tableau et le graphique.

## Les alertes

Une alerte par devise qui **change de camp** (haussier, neutre, baissier) :
`🚨 **ALERTE BIAIS FX** | \`<DEV>\` passe de <ancien> à <nouveau> · <raison en dix mots au plus>`

Un changement de degré dans le même camp (par exemple Faiblement haussier → Haussier) met à jour le tableau et le salon, sans alerte.
