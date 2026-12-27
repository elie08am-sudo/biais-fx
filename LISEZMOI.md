# Biais FX

Une page web qui tient à jour les biais fondamentaux de 8 devises sur 7 échéances, de 1 jour à 1 an. Deux fois par jour, une tâche planifiée Claude collecte plus de 100 sources officielles gratuites, raisonne, écrit la grille et la pousse ici. Cloudflare Pages met la page en ligne à chaque envoi.

| Fichier | Rôle |
|---|---|
| `CONSIGNE.md` | la procédure du bot à chaque passage |
| `METHODE.md` | comment un biais est décidé, avec la source de chaque règle |
| `FORMATS.md` | la forme exacte de ce que le bot écrit |
| `SOURCES.md` | d'où viennent les données, ce qui est vérifié et ce qui manque |
| `scripts/sources.py` | la collecte, les fiches par devise, les fils d'actualité |
| `scripts/page.py` | contrôle des biais, publication, bilan |
| `scripts/valeur.py`, `scripts/donnees.py` | juste valeur de court terme ; calendrier, moteurs, fixings |
| `site/` | la page, et ses données : `grille.json`, `donnees.json`, `cours.json` |
| `site/exemple/` | données d'exemple, affichées tant que le bot n'a rien écrit |
| `grille_historique.csv`, `preuves.csv` | chaque biais et chaque fait, pour mesurer la réussite |
| `probabilites.csv`, `indicateurs.csv` | probabilités de réunion et valeurs relevées, jour par jour |
| `sources_etat.json`, `sources_corrections.json` | état de chaque source ; adresses corrigées |
| `lecons.md`, `journal.md`, `bilans/` | ce que le bot apprend de ses erreurs |

La fiabilité des biais n'est pas démontrée : le bilan du samedi sert à la mesurer. Ce n'est pas un conseil d'investissement.
