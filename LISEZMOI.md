# Biais FX

Une page web qui tient à jour les biais fondamentaux de 8 devises sur 7 échéances, de 1 jour à 1 an. Deux fois par jour, une tâche planifiée Claude collecte plus de 100 sources officielles gratuites, raisonne, écrit la grille et la pousse ici. Cloudflare met la page en ligne à chaque envoi.

| Fichier | Rôle |
|---|---|
| `CONSIGNE.md` | la procédure du bot à chaque passage |
| `METHODE.md` | comment un biais est décidé, avec la source de chaque règle |
| `FORMATS.md` | la forme exacte de ce que le bot écrit |
| `SOURCES.md` | d'où viennent les données, ce qui est vérifié et ce qui manque |
| `scripts/sources.py` | la collecte, les fiches par devise, les fils d'actualité |
| `scripts/mesures.py` | le score chiffré des 8 devises sur 7 échéances, et son test sur dix ans |
| `scripts/page.py` | contrôle des faits, score final, publication, bilan, explication des erreurs |
| `scripts/journal.py` | le biais contre le mouvement réel : périodes, verdicts, statistiques |
| `scripts/valeur.py`, `scripts/donnees.py` | juste valeur de court terme ; calendrier, moteurs, fixings |
| `wrangler.jsonc` | ce que Cloudflare met en ligne : le dossier `site`, rien d'autre |
| `site/` | la page, et ses données : `grille.json`, `donnees.json`, `cours.json`, `journal.json`, `guide.json`, `scores.json` (les 56 scores de chaque passage, et la part des mesures et des faits), `passe.json` (un an de scores recalculés, mesures seules), `test.json` (les mesures jugées sur dix ans, par échéance et par devise), `seance.json` (le biais 1 jour face au mouvement de la journée) |
| `site/scalping.html` | la page scalping, à garder en colonne à gauche de l'écran : biais de chaque devise à 1, 2 et 3 jours, tirés des moteurs du jour et des faits des trois derniers jours (`site/scalping.json`) ; chaque biais est jugé contre les cours (`site/resultats.json`) |
| `etudes/` | les études sur 2012-2022 : ce qui a été testé, et ce qui ne marche pas |
| `worker/index.js` | le direct de la page scalping (`/api/fil`, `/api/cours`), sans clé ni compte |
| `CONSIGNE.md` | l'aiguillage : `CONSIGNE_COMPLETE.md` le matin et le soir, `CONSIGNE_COURTE.md` en journée |
| `etudes/` | études ponctuelles, jamais lancées par le bot |
| `site/exemple/` | données d'exemple, affichées tant que le bot n'a rien écrit |
| `grille_historique.csv`, `preuves.csv`, `revues.csv` | chaque biais, chaque fait et chaque erreur expliquée |
| `probabilites.csv`, `indicateurs.csv` | probabilités de réunion et valeurs relevées, jour par jour |
| `sources_etat.json`, `sources_corrections.json` | état de chaque source ; adresses corrigées |
| `GUIDE.md`, `regles.csv`, `controles.csv` | ce que le bot apprend de ses erreurs, refait à chaque passage (`scripts/guide.py`) |
| `journal.md`, `bilans/` | comptes rendus de chaque passage, bilans du mois |

La fiabilité des biais n'est pas démontrée : le bilan du samedi sert à la mesurer. Ce n'est pas un conseil d'investissement.
