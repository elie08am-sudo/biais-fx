# MÉTHODE d'analyse

Chaque règle indique sa source, ou porte la mention **convention personnelle** quand c'est un choix de ce système.

## 1. Ce qu'est un biais

- **Définition** : la force attendue d'une devise face aux 7 autres, sur 7 à 14 jours. *Convention personnelle.*
- **Échelle** : 🟢🟢 Fortement haussier (+3) · 🟢 Haussier (+2) · 🟡 Faiblement haussier (+1) · ⚪ Neutre (0) · 🟠 Faiblement baissier (-1) · 🔴 Baissier (-2) · 🔴🔴 Fortement baissier (-3).
- **Camp** : haussier (+1 à +3), neutre (0), baissier (-1 à -3).
- **Degrés**, *convention personnelle* destinée à rester cohérente d'un passage à l'autre :
  - **Faiblement** : léger avantage, ou moteurs partagés dont un seul penche nettement ;
  - **sans adverbe** : les moteurs dominants de la devise penchent du même côté ;
  - **Fortement** : moteurs dominants alignés, nette majorité des avis dans le même sens, et pas de positionnement extrême dans ce sens (sinon le risque de débouclage limite le potentiel).
- **Neutre** ne veut pas dire « vendre » ni « acheter » : les risques sont équilibrés ou trop incertains.

## 2. Le principe central : ce qui est pricé contre ce qui surprendrait

Un mouvement attendu est déjà dans le prix ; seule la surprise fait bouger la devise.
- La Réserve fédérale le résume : une décision conforme aux attentes est déjà intégrée dans le taux de change et a peu d'effet. Source : [Fed, IFDP Notes, 2017](https://www.federalreserve.gov/econres/notes/ifdp-notes/the-sensitivity-of-the-us-dollar-exchange-rate-to-changes-in-monetary-policy-expectations-20170922.htm).
- Les notes quotidiennes d'ING chiffrent ce qui est pricé avant chaque réunion (par exemple « une décision n'est pricée qu'à 85 % ») et raisonnent sur la surprise. Source : [ING, FX Daily](https://think.ing.com/articles/daily-fx-dollar-stays-soft-ahead-of-busy-week/).

Chaque conclusion suit donc la chaîne : **pricé → ce qui surprendrait dans chaque sens → de quel côté penche le déséquilibre**. Les banques concluent en « risques penchés à la hausse ou à la baisse » plutôt qu'en certitude : ING écrit par exemple « surtout des risques baissiers pour EUR/USD cette semaine ». Source : [ING, FX Daily](https://think.ing.com/articles/fx-daily-new-central-bank-calls-unchanged-eur-usd-view).

## 3. Les moteurs, dans l'ordre où on les examine

L'ordre ci-dessous reprend les ingrédients récurrents des notes FX d'ING (pricing des banques centrales, rendez-vous de la semaine, positionnement, écart de taux courts). L'ordre exact est une *convention personnelle*. **Le poids de chaque moteur dépend de la devise** : lis sa fiche `connaissances/devises/<DEVISE>.md` (moteurs classés). Ne réduis jamais une devise aux seuls taux.

1. **Politique monétaire.**
   - Ce que le marché price (prochaine réunion, chemin sur 6 à 12 mois) ; ce que la banque centrale dit elle-même (guidance, discours, votes) ; et **l'écart entre les deux**. Si le marché va plus loin que la banque centrale, le risque est un recul de la devise ; s'il reste en deçà, il reste du potentiel. Exemple : en novembre 2026, une analyse reprise par FXStreet jugeait qu'une hausse de la BoE en décembre, pricée à pile ou face, n'était cohérente ni avec les données ni avec la communication de la banque ([FXStreet](https://www.fxstreet.com/analysis/boe-signals-a-february-rate-rise-after-unanimous-hike-202611060909)).
   - Les écarts de taux persistants expliquent une grande part des variations du dollar face aux devises du G10 ([BFI, Université de Chicago, 2024](https://bfi.uchicago.edu/wp-content/uploads/2024/09/BFI_WP_2024-114.pdf)).
2. **Données face au consensus** : surprises, révisions, tendance des surprises sur plusieurs semaines (`surprises.csv`).
3. **Climat de risque** : aversion ou appétit pour le risque, actions, volatilité. En général, USD, JPY et CHF profitent de l'aversion ; AUD, NZD et CAD de l'appétit (voir les fiches).
4. **Matières premières** : pétrole pour le CAD, minerai de fer et métaux pour l'AUD, produits laitiers pour la NZD, énergie importée pour le JPY et l'EUR.
5. **Politique, budget, géopolitique** : élections, crises, droits de douane, sanctions.
6. **Positionnement** : un positionnement extrême rend la devise sensible à une surprise contraire. ING le signale dans ses notes (par exemple « GBP : les positions vendeuses sont énormes », [ING, FX Daily](https://think.ing.com/articles/daily-fx-dollar-stays-soft-ahead-of-busy-week/)). Extrême = centile 3 ans au-dessus de 90 ou sous 10 (*convention personnelle*).
7. **Interventions et verbal des autorités** (Japon, Suisse) : voir les fiches JPY et CHF.
8. **Calendrier** : jours fériés, fin d'année, fin d'exercice japonais (rapatriements), publications reportées.

**Valorisation courte (à venir, pas encore automatisée).** ING suit un « modèle de juste valeur à court terme » fondé notamment sur l'écart de swaps à 2 ans, et montre que ce lien peut devenir quasi nul ([ING, 2023](https://think.ing.com/articles/heres-why-eur-usd-is-not-trading-higher-on-the-fed-repricing)). Si tu cites un écart de valorisation trouvé dans une note de banque, cite aussi la force du lien quand elle est donnée.

## 4. Le test de l'avocat du diable (obligatoire)

Pour chaque devise, avant de décider, écris dans `journal.md` le meilleur argument haussier et le meilleur argument baissier, puis pourquoi ta décision l'emporte. Le paragraphe Discord doit permettre de répondre à « pourquoi pas haussier ? » et à « pourquoi pas baissier ? ». *Convention personnelle.*

## 5. Stabilité (anti-bruit)

*Convention personnelle*, pour éviter qu'un passage contredise le précédent sans raison :
- Hors revue complète, garde le biais précédent, sauf :
  1. un fait nouveau, daté et important (décision ou changement de ton d'une banque centrale, surprise nette sur une donnée majeure, choc géopolitique, intervention) ;
  2. un changement net de ce que le marché price (par exemple une probabilité de prochaine réunion qui bouge de plus de 20 points, ou un chemin à 6 mois qui bouge de plus de 15 pb) ;
  3. une bascule de la majorité des avis, sur au moins 5 organisations.
- Un mouvement de prix seul ne suffit jamais.
- Une attente avant un événement ne change rien : seul le résultat publié compte.
- Un week-end sans fait nouveau ne change rien.
- Pas de deuxième changement de camp pour une même devise le même jour, sauf décision de banque centrale ou fait officiel nouveau.
- Au moindre doute, ne change rien. **Mais** après une vraie surprise contraire au biais, ne reste pas figé : réévalue.
- Pendant les fêtes de fin d'année, la liquidité est faible : n'y change de camp que sur un fait officiel majeur.

## 6. Les avis d'analystes

Ils montrent ce que le marché pense déjà ; ils ne prouvent rien. Les études sur la précision des prévisionnistes de change sont mitigées : sur la couronne suédoise, aucun participant régulier ne bat nettement l'hypothèse d'un cours inchangé ([Örebro, 2023](https://www.oru.se/globalassets/oru-sv/institutioner/hh/workingpapers/workingpapers2023/wp-2-2023.pdf)) ; au Chili, les résultats dépendent de l'enquête et de la référence choisie ([MPRA 90432](https://mpra.ub.uni-muenchen.de/90432/1/MPRA_paper_90432.pdf)). Aucune de ces études ne porte sur 1-2 semaines et le G8.

Un biais contre la majorité des avis est permis, mais il doit être justifié, et le message doit le dire.

## 7. Mesurer si ça marche

Le système ne promet pas de battre le hasard ; il doit pouvoir montrer s'il échoue. Chaque samedi, `scripts/donnees.py performance` relève la variation réelle de chaque devise face aux 7 autres (taux de référence BCE), et `bilan` la compare à une référence naïve. Sous une vingtaine de semaines, les pourcentages ne prouvent rien.
