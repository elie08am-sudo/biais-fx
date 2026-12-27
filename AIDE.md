# Aide

| Où | Quoi |
|---|---|
| `biais-fx.elie08am.workers.dev` | la page |
| `claude.ai/code/routines` → Biais FX | lancer un passage, lire les comptes rendus |
| ce dépôt | la mémoire du bot. Chaque envoi sur `main` met la page à jour en une minute environ |

Passages automatiques : 7 h 17 et 22 h 17. **Run now** sans texte lance un passage normal ; avec `SOURCES`, le bot teste et répare ses sources.

| Ce que tu vois | Ce que ça veut dire |
|---|---|
| « Données d'exemple » | `site/grille.json` manque : lis la fin du dernier compte rendu |
| L'heure en haut à droite en rouge clair | aucun passage depuis plus de 30 heures (54 le week-end) |
| Des cases hachurées | le bot n'a pas pu les refaire : l'ancienne version reste affichée |
| Des sources en rouge (clic sur l'heure) | normal pour quelques-unes ; au-delà de vingt, il y a un problème |
| Page introuvable ou « Hello World » | `wrangler.jsonc` ou le dossier `site` n'est plus à la racine |
