# FORMATS : ce que tu écris dans `sortie/publication.json`

Tu n'écris que ce fichier. `scripts/page.py` le contrôle, calcule l'historique et fabrique `site/grille.json`.

```json
{
  "cases": {
    "JPY": {
      "1m": {
        "niveau": "Haussier",
        "court": "La hausse de mars passe de 55 % à 66 % : le marché rapproche la BoJ.",
        "resume": "Le marché rapproche la prochaine hausse de la BoJ alors que le taux américain à 2 ans recule. L'écart de taux, premier moteur du yen, se réduit des deux côtés. Les fonds restent vendeurs, ce qui laisse de la place à des rachats.",
        "moteurs": [{"nom": "Écart de taux à 2 ans avec les États-Unis", "preuve": "corrélation de −0,62 sur 60 jours"}],
        "pour": [
          {"fait": "Cumul de hausses attendu de la BoJ à 3 mois : +17 pb", "mecanisme": "Un taux japonais plus haut réduit le gain des positions financées en yens.", "canal": "anticipations BoJ", "poids": "fort", "donnee": "pricing3m_JPY"},
          {"fait": "Salaires de base +3,1 % sur un an contre +2,8 % attendu", "mecanisme": "La BoJ attend des salaires durables pour continuer à monter.", "canal": "salaires", "poids": "moyen", "source": "Ministère du Travail du Japon", "lien": "https://…", "date": "2027-01-08"}
        ],
        "contre": [
          {"fait": "Pétrole Brent à 88,00 $, +6,9 % en un mois", "mecanisme": "Le Japon importe presque toute son énergie.", "canal": "matières premières", "poids": "faible", "donnee": "brent"}
        ],
        "pas_plus_haut": "Les deux tiers de la hausse de mars sont déjà dans les prix.",
        "pas_plus_bas": "La position vendeuse des fonds rend le yen sensible à toute surprise de la BoJ.",
        "bascule": "Des salaires sous +2,5 % dans la publication du 08/02, ou un statu quo de mars repassé au-dessus de 60 %.",
        "changement": "Salaires de novembre publiés le 08/01, au-dessus du consensus."
      }
    }
  },
  "agenda": [
    {"quand": "2027-01-22T04:00", "devise": "JPY", "evenement": "Décision de la BoJ", "attendu": "statu quo (96 %)", "enjeu": "indices sur mars"}
  ],
  "taux": {
    "USD": {"banque": "Fed", "reunion_iso": "2027-01-27", "source": "CME FedWatch", "cote_le": "2026-12-27",
            "issues": [{"issue": "statu quo", "actuel": 21, "semaine": 24}, {"issue": "hausse 25 pb", "actuel": 79, "semaine": 76}]}
  },
  "coherence": {"1a": "raison d'un panier déséquilibré, seulement si c'est voulu"}
}
```

Les chiffres de cet exemple sont fictifs.

## Une case

| Champ | Règle |
|---|---|
| `niveau` | un des 7 degrés : Fortement haussier, Haussier, Faiblement haussier, Neutre, Faiblement baissier, Baissier, Fortement baissier |
| `court` | la bulle au survol : une phrase, 180 caractères au plus, avec le chiffre ou le fait qui décide |
| `resume` | la synthèse du dossier : 3 à 5 phrases, sans rien qui ne soit porté par un fait listé |
| `moteurs` | 1 à 3 moteurs, chacun avec sa preuve chiffrée |
| `pour`, `contre` | les faits, au moins un de chaque côté. Au total : 2 à 1 jour, 4 à 1 semaine, 5 à 2 semaines, 6 au-delà |
| `pas_plus_haut`, `pas_plus_bas` | pourquoi pas un cran de plus, pourquoi pas un cran de moins |
| `bascule` | le fait daté ou le chiffre qui ferait changer ce biais (obligatoire sauf à 1 jour) |
| `changement` | le fait nouveau, obligatoire quand le niveau change (sauf à 1 jour) |
| `maintien` | la raison d'un écart d'un cran avec le calcul, sinon absent |

## Un fait

- `fait` : le chiffre et son point de comparaison, ou la décision, ou la déclaration exacte. Jamais « selon X » ni « d'après X ».
- `mecanisme` : une phrase, par où ce fait atteint la devise.
- `canal` : ce par quoi il agit, en deux ou trois mots, toujours écrits pareil (« anticipations BoJ », « inflation », « emploi », « activité », « risque », « matières premières », « positionnement », « commerce extérieur », « valorisation », « budget », « interventions »). Deux faits du même canal dans le même sens comptent au plus 3 à eux deux.
- `poids` : fort, moyen, faible ou nul (`METHODE.md`, section 4 bis). `nul` : le meilleur argument du camp opposé quand il ne pèse rien ; il est affiché sans compter.
- **D'où il vient**, une des deux formes :
  - `donnee` : la clé d'un indicateur de la fiche (première colonne), ou `reunions_<DEV>`, `pricing3m_<DEV>`, `pricing6m_<DEV>`. Le script ajoute la source, le lien et la date, et **vérifie que le chiffre du texte est bien celui de la collecte** ;
  - `source`, `lien` (adresse https complète) et `date` (date de publication, AAAA-MM-JJ) pour un fait lu en ligne.

Âge maximal d'un fait lu en ligne, en jours : 3 à 1 jour, 8 à 1 semaine, 14 à 2 semaines, 35 à 1 mois, 60 à 3 mois, 100 à 6 mois, 130 à 1 an. Une donnée mensuelle de la collecte ne peut porter une échéance courte que dans les trois jours qui suivent sa parution (« Valeurs nouvelles » dans la fiche).

## Les explications d'erreurs (`sortie/revue.json`)

Une liste, une entrée par ligne affichée par `page.py revue` :

```json
[{"horizon": "1s", "periode": "2027-01-04", "devise": "USD", "type": "autre moteur",
  "cause": "Les PMI du 06/01 ont fait passer la hausse de janvier de 79 à 48 %."}]
```

`type` : `fait faux`, `mécanisme faux`, `déjà pricé`, `autre moteur` ou `choc imprévu`. `cause` : un fait daté, 20 à 240 caractères, affiché dans l'onglet Journal.

## Les règles du guide (`sortie/regles.json`)

Une liste, une entrée par erreur répétée que `page.py guide` a signalée :

```json
[{"motif": "canal:emploi", "devises": [], "canal": "emploi",
  "regle": "Un chiffre d'emploi conforme au consensus reçoit le poids nul ; seule une surprise ou une révision compte."}]
```

`motif` : l'identifiant exact affiché. `devises` : codes concernés, vide pour toutes. `canal` : vide si la règle vise la devise entière. `regle` : 30 à 240 caractères, sur la façon de peser.

## L'agenda

Les rendez-vous des deux prochaines semaines pour les 8 devises, et la prochaine décision de chaque banque centrale. `quand` à l'heure de Paris. `attendu` : le consensus ou la probabilité. `enjeu` : ce que ce rendez-vous peut changer, en quelques mots. Tous les rendez-vous d'importance forte du calendrier doivent y être.

## Style

Note de recherche : impersonnel, phrases courtes, jamais « tu ». Pas de conseil d'achat ou de vente. Nombres à la française (3,1 % ; +17 pb ; 88,00 $). Pas de recopie de titres ou de phrases d'articles : tes mots, leur chiffre, leur lien.
