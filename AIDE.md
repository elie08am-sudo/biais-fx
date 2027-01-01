# Aide

| Où | Quoi |
|---|---|
| `biais-fx.elie08am.workers.dev` | la page |
| `claude.ai/code/routines` → Biais FX | lancer un passage, lire les comptes rendus |
| ce dépôt | la mémoire du bot. Chaque envoi sur `main` met la page à jour en une minute environ |

Passages automatiques : avant 8 h et après 21 h, la grille complète et le scalping ; entre les deux, du lundi au vendredi, le scalping seul. Horaires conseillés : 6 h 47 (avant Londres), 11 h 47 (données européennes), 14 h 47 et 16 h 47 (données américaines de 14 h 30 et 16 h), 21 h 47 (Fed, clôture), soit `CRON_TZ=Europe/Paris 47 6,11,14,16,21 * * *`. **Run now** sans texte lance un passage normal ; avec `SOURCES`, le bot teste et répare ses sources.

| Ce que tu vois | Ce que ça veut dire |
|---|---|
| « Données d'exemple » | `site/grille.json` manque : lis la fin du dernier compte rendu |
| L'heure en haut à droite en rouge clair | aucun passage depuis plus de 30 heures (54 le week-end) |
| Des cases hachurées | le bot n'a pas pu les refaire : l'ancienne version reste affichée |
| Des sources en rouge (clic sur l'heure) | normal pour quelques-unes ; au-delà de vingt, il y a un problème |
| Page introuvable ou « Hello World » | `wrangler.jsonc` ou le dossier `site` n'est plus à la racine |
