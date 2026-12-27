# GUIDE · 27/12/2026 22:21

Refait par `scripts/guide.py` à chaque passage. Ne pas modifier à la main : ce serait effacé au passage suivant.

## Règles à appliquer

- **R1** (à l'essai, 0/0 depuis le 12/12) · USD · Pendant un choc de risque ou à la veille de la Fed, un argument contre le dollar fondé sur une donnée ou sur « déjà pricé » reste faible.
- **R2** (à l'essai, 0/0 depuis le 19/12) · JPY · Tant que la BoJ ou le risque d'intervention sont le thème du moment, « la Fed monte » reste un argument faible contre le yen.
- **R3** (à l'essai, 0/0 depuis le 19/12) · CAD · Une donnée canadienne décevante ne devient « forte » qu'après deux jours de réaction du cours, et le pétrole compte dans les deux sens.
- **R4** (à l'essai, 0/0 depuis le 26/12) · EUR GBP · positionnement · Une position extrême des fonds, sans rendez-vous daté qui puisse surprendre la foule, reste un argument faible.
- **R5** (à l'essai, 0/0 depuis le 26/12) · JPY · Une hausse pricée à plus de 80 % n'est pas un argument moyen : seul un signal sur le calendrier suivant compte.
- **R6** (à l'essai, 0/0 depuis le 26/12) · AUD · Tant que l'AUD suit la Bourse américaine, un argument contre lui fondé sur la RBA, sans donnée nouvelle, reste faible.

## Erreurs répétées sans règle

Aucune.

## Où en est le bot

| échéance | dans le sens | périodes closes | référence naïve | état |
|---|---|---|---|---|
| 1 jour | 0/0 | 0 |  | aucune période close |
| 1 semaine | 0/0 | 0 |  | aucune période close |
| 2 semaines | 2/3 | 1 | 0 % | trop tôt |
| 1 mois | 0/0 | 0 |  | aucune période close |
| 3 mois | 0/0 | 0 |  | aucune période close |
| 6 mois | 0/0 | 0 |  | aucune période close |
| 1 an | 0/0 | 0 |  | aucune période close |

## Mesures seules, rejouées sur le passé

| échéance | dans le bon sens | intervalle à 95 % | les 2 premières moins les 2 dernières |
|---|---|---|---|
| 1 jour | 50,0 % | 48,7 à 51,2 % | -0,00 % par période |
| 1 semaine | 51,4 % | 48,9 à 53,9 % | +0,07 % par période |
| 2 semaines | 48,7 % | 45,5 à 51,9 % | -0,04 % par période |
| 1 mois | 48,6 % | 43,5 à 53,6 % | -0,12 % par période |
| 3 mois | 49,1 % | 41,9 à 56,3 % | -0,01 % par période |
| 6 mois | 49,5 % | 36,3 à 62,6 % | -0,33 % par période |

Là où l'intervalle contient 50 %, les mesures ne battent pas le hasard : un petit score n'y dit presque rien, et seul un fait net justifie d'insister.

## Erreurs relevées au contrôle, 7 jours

- chiffre inexact : 3
- aucun fait fort : 2

Sources en panne depuis trois passages ou plus : GDELT, intervention sur le yen (3).
