# GUIDE · 30/12/2026 22:26

Refait par `scripts/guide.py` à chaque passage. Ne pas modifier à la main : ce serait effacé au passage suivant.

## Règles à appliquer

- **R1** (à l'essai, 0/0 depuis le 12/12) · USD · Pendant un choc de risque ou à la veille de la Fed, un argument contre le dollar fondé sur une donnée ou sur « déjà pricé » reste faible.
- **R2** (à l'essai, 1/1 depuis le 19/12) · JPY · Tant que la BoJ ou le risque d'intervention sont le thème du moment, « la Fed monte » reste un argument faible contre le yen.
- **R3** (à l'essai, 1/2 depuis le 19/12) · CAD · Une donnée canadienne décevante ne devient « forte » qu'après deux jours de réaction du cours, et le pétrole compte dans les deux sens.
- **R4** (à l'essai, 0/0 depuis le 26/12) · EUR GBP · positionnement · Une position extrême des fonds, sans rendez-vous daté qui puisse surprendre la foule, reste un argument faible.
- **R5** (à l'essai, 1/1 depuis le 26/12) · JPY · Une hausse pricée à plus de 80 % n'est pas un argument moyen : seul un signal sur le calendrier suivant compte.
- **R6** (à l'essai, 1/2 depuis le 26/12) · AUD · Tant que l'AUD suit la Bourse américaine, un argument contre lui fondé sur la RBA, sans donnée nouvelle, reste faible.

## Erreurs répétées sans règle

Aucune.

## Où en est le bot

| échéance | dans le sens | périodes closes | référence naïve | état |
|---|---|---|---|---|
| 1 jour | 5/8 | 2 | 38 % | trop tôt |
| 1 semaine | 0/0 | 0 |  | aucune période close |
| 2 semaines | 2/7 | 2 | 14 % | trop tôt |
| 1 mois | 0/0 | 0 |  | aucune période close |
| 3 mois | 0/0 | 0 |  | aucune période close |
| 6 mois | 0/0 | 0 |  | aucune période close |
| 1 an | 0/0 | 0 |  | aucune période close |

## Mesures seules, rejouées sur le passé

| échéance | dans le bon sens | intervalle à 95 % | les 2 premières moins les 2 dernières |
|---|---|---|---|
| 1 jour | 50,0 % | 48,7 à 51,2 % | -0,00 % par période |
| 1 semaine | 50,0 % | 47,5 à 52,5 % | +0,01 % par période |
| 2 semaines | 48,9 % | 45,6 à 52,2 % | -0,12 % par période |
| 1 mois | 50,0 % | 45,1 à 54,9 % | -0,06 % par période |
| 3 mois | 52,5 % | 45,5 à 59,5 % | +0,02 % par période |
| 6 mois | 45,3 % | 32,6 à 57,9 % | -0,43 % par période |

Mesure par mesure, 31 cas testés, dont environ 1 passeraient par hasard. Ressortent : aucune. Ne change pas les poids pour autant : la décision revient au propriétaire.

Là où l'intervalle contient 50 %, les mesures ne battent pas le hasard : un petit score n'y dit presque rien, et seul un fait net justifie d'insister.

## Ce qui marche en direct : le score, les mesures seules, les faits seuls

| échéance | score | mesures | faits |
|---|---|---|---|
| 1 jour | 5/9 | 2/5 | 2/2 |

## Erreurs relevées au contrôle, 7 jours

- chiffre inexact : 31
- aucun fait fort : 14
- donnée absente de la collecte : 6
- avis présenté comme un fait : 3
- fait trop ancien : 1
- rendez-vous oublié : 1

Sources en panne depuis trois passages ou plus : Banque d'Angleterre, courbe des gilts (3), Banque d'Angleterre, courbe OIS (3), GDELT, détroit d'Ormuz (3), GDELT, droits de douane (8), GDELT, intervention sur le yen (9).
