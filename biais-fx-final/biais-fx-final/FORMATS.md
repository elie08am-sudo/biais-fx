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
| salon d'une devise | seulement si son biais change, ou si un fait nouveau et important la concerne |
| `taux` | seulement si la probabilité de l'issue la plus probable d'une prochaine réunion a bougé de 15 points ou plus depuis le passage précédent |
| `agenda` | le matin en semaine, seulement s'il y a un rendez-vous majeur dans la journée ; le dimanche soir |
| `positionnement` | seulement si une devise entre dans une zone extrême (centile au-dessus de 90 ou sous 10) |

Sans mention, le message est envoyé en silencieux.

## Le schéma complet

Les blocs absents ne sont pas publiés (par exemple `agenda` le soir, `positionnement` hors samedi, `performance` hors samedi matin). Le fichier est remplacé à chaque passage.

```json
{
  "horodatage_court": "lun. 07/12 22:17",
  "statut_marche": "marchés ouverts",

  "alertes": [
    "🚨 **ALERTE BIAIS FX** | `GBP` passe de Neutre à Faiblement haussier · PIB d'octobre nettement au-dessus des attentes"
  ],

  "tableau": {
    "mention": true,
    "texte": "Biais FX 7-14 j\nMis à jour : lun. 07/12 22:17 · marchés ouverts\nDevise | Biais               | Depuis | Prochain rendez-vous\nUSD    | Neutre              | 05/12  | ! mer 09/12 20:00 Fed\n…\nVérification : complète\nFiabilité non démontrée.",
    "biais": {"USD": 0, "EUR": -1, "GBP": 0, "JPY": 2, "CHF": 0, "CAD": 1, "AUD": -1, "NZD": -1}
  },

  "devises": {
    "GBP": {
      "mention": false,
      "texte": "⚪ **GBP · Neutre** · depuis le 05/12\n-# Mis à jour lun. 07/12 22:17 · marchés ouverts\nLa livre reste neutre. … (paragraphe sans chiffres)\n**Taux :** BoE 17/12 · hausse 25 pb : 84 % (hier 83 %, +1 pt)\n**À venir :** ven. 11/12 08:00 PIB d'octobre · jeu. 17/12 13:00 BoE\n**Avis :** 2 haussiers · 4 neutres · 0 baissier · [Investec](<https://…>) · [ING](<https://…>) · [Pantheon](<https://…>)",
      "taux": {
        "banque": "BoE",
        "reunion": "17/12",
        "source": "rateprobability.com, 07/12",
        "issues": [
          {"issue": "hausse 25 pb", "hier": 83.0, "aujourdhui": 84.1},
          {"issue": "statu quo", "hier": 17.0, "aujourdhui": 15.9}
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
```

Notes :
- `tableau.biais` : scores de -3 à +3, utilisés pour l'image.
- `devises.<DEV>.taux` : la prochaine réunion de **sa** banque centrale ; `hier` vaut `null` si tu n'as pas de valeur datée de la veille (le graphique n'est alors pas fait, et la ligne de texte dit seulement le chiffre du jour). N'invente jamais `hier`.
- `devises.<DEV>.avis` : décomptes des 7 derniers jours. Omets le bloc s'il n'y a aucun avis.
- `positionnement.lignes` et `performance` : recopie tels quels les résultats JSON de `donnees.py cftc` et `donnees.py performance`.

## Le tableau (bloc de code)

Garde ce format, l'utilisateur l'aime :
```
Biais FX 7-14 j
Mis à jour : <jour date heure> · <statut du marché>
Devise | Biais               | Depuis | Prochain rendez-vous
USD    | Neutre              | 05/12  | ! mer 09/12 20:00 Fed
EUR    | Faiblement baissier | 05/12  | jeu 17/12 14:15 BCE
… (ordre fixe : USD, EUR, GBP, JPY, CHF, CAD, AUD, NZD)
Vérification : complète  (ou : incomplète pour EUR, NZD)
Fiabilité non démontrée.
```
« ! » devant un rendez-vous majeur dans les 48 h. Aucune justification.

## Le salon d'une devise

```
<pastille> **<DEV> · <Biais>** · depuis le <date>
-# Mis à jour <jour date heure> · <statut du marché>
<Paragraphe de 3 à 5 phrases, SANS CHIFFRES>
**Changé :** <ancien → nouveau> et la raison en une phrase        (seulement si changé)
**Nouveau :** les faits publiés depuis le message précédent, 1 ou 2 phrases, avec lien   (seulement s'il y en a)
**Taux :** <banque> <réunion> · <issue> : <aujourd'hui> % (hier <x> %, <variation> pts)
**À venir :** les rendez-vous des 7 prochains jours, en une ligne
**Avis :** x haussiers · y neutres · z baissiers · [Org1](<…>) · [Org2](<…>) · [Org3](<…>)
-# Vérification incomplète : <raison courte>                        (seulement si incomplète)
```

Le paragraphe est le cœur du message. Écris-le comme pour un ami qui débute : pourquoi ce biais, ce qui soutient la devise, ce qui la freine, ce que le marché attend déjà, de quel côté penchent les risques, ce qui ferait changer d'avis. Sers-toi des moteurs de `METHODE.md` pour réfléchir, mais ne les liste pas. Inspire-toi de `connaissances/EXEMPLES_MESSAGES.md`.

Exemple :
> La livre reste neutre. La Banque d'Angleterre devrait monter ses taux le 17, mais le marché l'attend déjà presque entièrement, et il prévoit même plus de hausses que ce que la banque annonce : une hausse ne pousserait donc pas la livre beaucoup plus haut. L'activité dans les services tient bien, mais la croissance ralentit. Le chiffre de croissance de vendredi est le vrai test : un bon chiffre confirmerait la hausse, un mauvais ferait douter et pèserait davantage.

Si **Changé** ou **Taux** ont bougé de plus de 5 points, dis en quelques mots ce qui l'explique.

Avis : trois liens au plus, dont au moins un avis contraire au biais s'il existe ; si le biais va contre la majorité des avis, écris-le dans le paragraphe.

## Les alertes

Une alerte par devise qui **change de camp** (haussier, neutre, baissier) :
`🚨 **ALERTE BIAIS FX** | \`<DEV>\` passe de <ancien> à <nouveau> · <raison en dix mots au plus>`

Un changement de degré dans le même camp (par exemple Faiblement haussier → Haussier) met à jour le tableau et le salon, sans alerte.
