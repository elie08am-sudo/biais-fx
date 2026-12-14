# Bot de biais FX · FondaTrader

Ce dépôt est la mémoire et le mode d'emploi d'une tâche planifiée Claude qui tient à jour, deux fois par jour, les biais fondamentaux des 8 devises majeures sur le serveur Discord FondaTrader.

## Comment ça marche

1. À 7 h 17 et 22 h 17 (heure de Paris), une session Claude démarre dans le cloud.
2. Elle lit `CONSIGNE.md`, puis la méthode, les formats et les sources.
3. Les scripts Python récupèrent les chiffres officiels (taux BCE, positionnement CFTC).
4. Claude cherche les faits et les avis, décide les biais et rédige les messages dans `sortie/publication.json`.
5. `scripts/publier.py` fabrique les graphiques et publie sur Discord.
6. Tout est enregistré ici (`etat.json`, `historique.csv`, `journal.md`…) puis poussé sur GitHub.

## Les fichiers

| Fichier | Rôle |
|---|---|
| `CONSIGNE.md` | La procédure complète que suit le bot à chaque passage |
| `METHODE.md` | Comment un biais est décidé, avec les sources de chaque règle |
| `FORMATS.md` | Le format exact des messages Discord et de `sortie/publication.json` |
| `SOURCES.md` | Où chercher, ce qui marche et ce qui bloque |
| `connaissances/` | Fiches par devise, glossaire, questions fréquentes, cas délicats, exemples d'écriture |
| `scripts/publier.py` | Envoi sur Discord (diapos, graphiques, enregistrement des données) |
| `scripts/diapos.py` | Mise en page : page A4 quotidienne par devise, PDF complet, tableaux et graphiques (matplotlib) |
| `scripts/donnees.py` | Taux BCE, performance de la semaine, bilan, positionnement CFTC, calendrier Forex Factory |
| `scripts/valeur.py` | Juste valeur de court terme (écart de taux à 2 ans, VIX, pétrole) → salon de chaque devise et `valeur.csv` |
| `lecons.md` | Les erreurs répétées du bot et la règle qu'il en tire, relues avant chaque décision |
| `etat.json` | Biais actuels, identifiants des messages Discord, alertes en attente |
| `historique.csv` | Chaque changement de biais, avec sa raison et sa source |
| `avis.csv`, `surprises.csv`, `taux.csv` | Avis d'analystes, surprises de données, probabilités de taux (une ligne par jour, enregistrée par le script) |
| `arguments.csv` | Chaque point haussier, baissier ou neutre et chaque objection, à chaque passage |
| `releves/` | Copie complète de ce qui a été publié à chaque passage |
| `performance.csv`, `positionnement.csv` | Résultats de la semaine, positionnement CFTC (écrits par les scripts) |
| `journal.md`, `bilans/` | Le raisonnement de chaque passage, et un bilan chaque mois |

## Les salons Discord

`#tableau` (le tableau des biais), `#alertes` (changements de camp, avec mention), `#global` (les thèmes du moment), un salon par devise (fond sur 1-3 mois, puis court terme), `#taux` (toutes les probabilités, avec leurs graphiques), `#agenda`, `#positionnement`. Chaque passage publie de nouveaux messages : l'historique reste visible.

## Ce que ce bot n'est pas

- Ce n'est pas un conseil d'investissement.
- Il ne fait pas d'analyse technique.
- Sa fiabilité n'est pas démontrée. Les bilans du samedi et du mois servent justement à le vérifier.

## Tester sans rien publier

`python scripts/publier.py --simulation` affiche ce qui serait envoyé, sans aucun appel réseau.
