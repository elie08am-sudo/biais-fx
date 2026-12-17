# MÉTHODE d'analyse

Chaque règle indique sa source, ou porte la mention **convention personnelle** quand c'est un choix de ce système.

## 1. Ce qu'est un biais

- **Définition** : la force attendue d'une devise face aux 7 autres, sur 7 à 14 jours. *Convention personnelle.*
- **Conséquence arithmétique** : chaque paire compte deux fois, une fois dans chaque sens. Sur les 8 devises, les biais se compensent donc à peu près : si cinq devises sont baissières, au moins une autre doit être nettement haussière. Une somme des 8 biais au-delà de ±4 signale une devise mal notée.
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

### Ce que « déjà pricé » veut dire (et ne veut pas dire)

Une probabilité n'est pas « tout ou rien ». Avec la règle de CME (probabilité = points de base pricés ÷ taille du pas), une hausse de 25 pb attendue à 75 % représente environ 19 pb déjà dans les prix :
- si la hausse a lieu, il reste environ 6 pb à intégrer : petite surprise dans le sens de la hausse ;
- si elle n'a pas lieu, il faut retirer 19 pb : grosse surprise dans l'autre sens ;
- et **avant** la réunion, les données peuvent faire monter la probabilité vers 100 % (soutien progressif) ou la faire baisser.

Donc à 75 %, l'événement n'est pas « sans intérêt » : il reste 25 % à gagner d'ici la réunion si les données vont dans le bon sens, et un risque fort s'il n'a pas lieu. Ce qui compte : le **sens dans lequel la probabilité bouge** (de 50 à 75 % en une semaine, c'est un soutien en cours), et ce qui peut encore la faire bouger. « Déjà dans les prix » ne vaut que **au-dessus de 90 %**, quand il ne reste presque rien à intégrer. Le script refuse en dessous.

## 2 bis. Deux couches : le fond et le court terme

Les banques séparent leurs vues de fond (prévisions trimestrielles, notes mensuelles) de leurs vues tactiques (notes quotidiennes et hebdomadaires, comme les FX Daily d'ING). Le bot fait de même, en deux couches :

- **Le fond (1 à 3 mois)** : le cycle de la banque centrale et l'écart entre ce qu'elle dit et ce que le marché price sur 6 à 12 mois ; la tendance des données sur 3 à 6 mois, révisions comprises ; le régime de risque ; les matières premières et les termes de l'échange ; la politique et le budget ; le positionnement. Il change rarement.
- **Le court terme (1 à 14 jours)** : les faits nouveaux, les rendez-vous à venir dans l'ordre, ce qui est pricé avant chacun, ce qui surprendrait, et de quel côté penche le risque.

**Règle de combinaison** (*convention personnelle*) : le biais = le score du fond, ajusté d'un cran au plus par le court terme (+1 si le risque penche à la hausse, -1 s'il penche à la baisse, 0 s'il est équilibré). Exemple : fond baissier (-2) et risque de rebond à court terme (tout le monde est déjà vendeur avant un rendez-vous) donnent Faiblement baissier (-1). Le court terme seul ne fait jamais changer de camp : seul un fait nouveau qui change le fond le peut.

**Habitudes de raisonnement des économistes de marché**, tirées de notes publiées (par exemple Stephen Innes et Marc Chandler, notes du 7 décembre 2026 sur investing.com, et les FX Daily d'ING) :
- **« Hawkish » n'est pas « plus hawkish que ce qui est pricé ».** Une banque centrale ferme ne soutient sa devise que si elle va au-delà de ce que le marché a déjà intégré.
- **Ce que le marché possède déjà.** Si les fonds sont déjà massivement acheteurs, une bonne nouvelle rapporte peu et une mauvaise coûte cher.
- **La tendance avant le chiffre isolé.** Une révision des mois précédents ou la moyenne sur 3 à 6 mois peut compter plus que le chiffre du mois. La qualité de la donnée compte aussi (taux de réponse faible, effets saisonniers).
- **La chaîne des rendez-vous.** Chaque événement change la lecture du suivant (par exemple une décision de banque centrale suivie d'un chiffre d'inflation).
- **Les signaux croisés.** Une hausse des taux courts accompagnée d'une baisse des taux longs et de Bourses nerveuses n'a pas le même sens qu'une hausse de taux portée par la croissance.
- **Quel côté de la paire bouge ?** Une paire peut monter parce qu'une devise est forte ou parce que l'autre est faible ; le remède et le biais ne sont pas les mêmes.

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

## 3 bis. Identifier le moteur dominant du moment

Les moteurs n'ont pas tous le même poids, et ce poids change avec le temps. ING le montre avec les « bêtas glissants » de son modèle EUR/USD : l'écart de taux à 2 ans était le moteur le plus important d'EUR/USD fin 2021, puis son coefficient est tombé presque à zéro, le climat de risque retenant la paire ([ING, 2023](https://think.ing.com/articles/heres-why-eur-usd-is-not-trading-higher-on-the-fed-repricing)).

Le bot fait une version simple de ce suivi : `scripts/donnees.py moteurs` calcule, pour chaque devise face aux 7 autres, la corrélation glissante (60 jours, et 20 jours pour voir un changement) avec le taux américain à 2 ans, la Bourse américaine, le VIX et le pétrole. Seuils *convention personnelle* : lien fort si |r| ≥ 0,6, moyen si ≥ 0,4, sinon aucun moteur de marché ne domine.

Limites à garder en tête :
- une corrélation n'est pas une cause : c'est un indice de ce que le marché regarde, à croiser avec les faits ;
- l'effet de panier peut créer de faux liens (voir `CONSIGNE.md`, étape 7) ;
- les taux à 2 ans des autres pays ne sont pas encore inclus (pas de source quotidienne gratuite pour tous) : les écarts de taux propres à chaque devise restent jugés à partir des probabilités de taux et des faits ;
- les moteurs propres à une devise (budget, élection, intervention, enchères laitières, minerai de fer) ne sont pas dans le calcul : c'est à Claude de les repérer dans l'actualité.

**Valorisation courte (à venir, pas encore automatisée).** ING suit un « modèle de juste valeur à court terme » fondé notamment sur l'écart de swaps à 2 ans, et montre que ce lien peut devenir quasi nul ([ING, 2023](https://think.ing.com/articles/heres-why-eur-usd-is-not-trading-higher-on-the-fed-repricing)). Si tu cites un écart de valorisation trouvé dans une note de banque, cite aussi la force du lien quand elle est donnée.

## 3 ter. Le prix est-il là où il devrait être ? (juste valeur de court terme)

Les banques estiment une « juste valeur de court terme » : on explique le cours par ses moteurs de marché sur une fenêtre glissante, et on regarde l'écart entre le cours et le modèle. ING, par exemple, utilise l'écart de taux swap à 2 ans, la performance relative des actions, la pente des courbes, le sentiment de risque et, pour les devises de matières premières, leurs prix, avec des régressions glissantes ([ING, 2021](https://think.ing.com/downloads/pdf/article/g10-fx-short-term-valuation-most-currencies-have-further-to-run-vs-usd)) ; ING lit les écarts en écarts-types et juge notable un écart au-delà de 1,5 ([ING, 2024](https://think.ing.com/articles/g10-fx-valuation-round-up/)).

Version du bot (`scripts/valeur.py`), plus simple faute de données gratuites (pas de performance relative des actions) : chaque devise face au dollar, expliquée par l'écart de rendement souverain à 2 ans avec les États-Unis, l'écart de pente des courbes (10 ans moins 2 ans), le VIX et, pour le CAD, le pétrole. Trois précautions :
- **calcul hors échantillon** : la juste valeur du jour vient de coefficients estimés sur les 120 jours de bourse précédents, sans le jour lui-même ; le graphique montre la juste valeur telle qu'elle était calculée chaque jour, sans relecture du passé ;
- **R²** de la fenêtre d'estimation (part du cours expliquée) ;
- **historique de l'indicateur** sur environ un an : à chaque franchissement de ±1,5 écart-type, l'écart s'est-il réduit de moitié en 10 jours de bourse, et le cours est-il allé vers la juste valeur ? Ce taux, propre à chaque devise, dit si l'indicateur mérite d'être utilisé pour elle.

Lecture :
- |z| ≥ 1,5 avec R² ≥ 0,4, et un historique où l'écart s'est refermé plus d'une fois sur deux : le prix s'est écarté de ses moteurs. Cela devient un point `valorisation` (faible ou moyen, jamais fort) **dans le sens d'un retour** vers la juste valeur, avec pour `quand` le rendez-vous qui pourrait le déclencher ;
- regarde aussi d'où vient l'écart : « l'écart de taux a bougé de X pb en 20 jours et le prix non » se dit simplement, et c'est souvent l'argument le plus parlant ;
- R² < 0,4 : le modèle n'explique pas la devise en ce moment (souvent parce qu'un thème propre domine). N'en tire rien ;
- limites : un écart peut durer des semaines ; il se referme parfois par les moteurs et non par le prix ; le modèle ne connaît pas la politique ni les interventions. *Fenêtre de 120 jours et choix des facteurs : convention personnelle.*

## 4. Le test de l'avocat du diable (obligatoire)

Pour chaque devise, avant de décider, écris dans `journal.md` le meilleur argument haussier et le meilleur argument baissier, puis pourquoi ta décision l'emporte. Le message Discord doit permettre de répondre à « pourquoi pas plus haut ? » et à « pourquoi pas plus bas ? » (champs `pas_plus_haut` et `pas_plus_bas`), et aux objections les plus fortes. *Convention personnelle.*

## 4 bis. Le poids des points, et pourquoi certains comptent peu

*Grille de convention personnelle, construite sur le principe de la section 2 (ce qui est pricé contre ce qui surprendrait).*

**Ce qui est un point.** Sur 7 à 14 jours, une devise bouge quand ce que le marché attend change. Cela arrive à un **rendez-vous** (une donnée, une réunion, un discours) ou par un **choc** (risque, politique, matières premières). Un point doit donc être un fait relié à un de ces moments. Une opinion d'analyste n'est pas un point : elle résume des faits que le marché connaît déjà ; elle va dans les avis. Un fait lent (factures d'énergie, budget, salaires sur un an) agit par la banque centrale et par l'inflation des mois suivants. Il nourrit le **fond**, et ne devient un point de court terme que le jour où une donnée ou une réunion le teste.

**Le barème** *(convention personnelle, appliquée par le script)* : fort = 3, moyen = 2, faible = 1, **plafond de 3 par canal et par sens** (plusieurs faits qui agissent par le même canal ne comptent pas plus qu'un fait fort). Solde = poids haussiers − poids baissiers. Si le solde atteint +3, le court terme penche à la hausse (+1 cran par rapport au fond) ; s'il atteint −3, à la baisse (−1 cran) ; sinon il est équilibré. Biais = score du fond + ce cran, entre −3 et +3. Le calcul est affiché dans le salon, pour que chacun voie d'où vient le biais.

**Poids d'un point haussier ou baissier :**
- **fort** : a déjà déplacé, ou peut déplacer à lui seul, ce que le marché attend dans les 14 jours. Une surprise ou un changement de ton d'une banque centrale, un écart net entre ce qu'elle annonce et ce que price le marché à la veille de sa réunion, une donnée majeure nettement hors consensus, un choc de risque, une intervention, ou le moteur dominant avec un lien fort qui vient de bouger ;
- **moyen** : va dans le sens indiqué et sera testé par un rendez-vous dans la fenêtre, mais il est en partie pricé, ou son lien avec la devise est moyen ;
- **faible** : réel, mais secondaire pour cet horizon (il nourrit surtout le fond).

Précisions tirées des lectures (`connaissances/lectures/`) : une deuxième ou troisième estimation du PIB est un point faible sauf révision nettement hors consensus ; dans un rapport d'emploi, ce que font les salaires pèse plus pour la banque centrale que le nombre d'emplois.

Tirées de Barroso et Santa-Clara (JFQA 2015, tableaux 2, 3 et 6 ; fiche `barroso-santa-clara-2015-carry.md`) :
- le solde courant et le taux de change réel (parité de pouvoir d'achat) n'ont aucun pouvoir prédictif, même à un mois : jamais un point fort ou moyen ;
- dans le fond, c'est le signe du différentiel de taux contre l'USD qui compte le plus, plus que sa taille ;
- quand le VIX ou la volatilité des changes monte nettement pendant la semaine, un point « taux élevés, la devise attire le carry » ne peut pas être fort : les rendements du carry baissent justement dans ces moments. C'est une sensibilité simultanée, pas un signal avancé.

Un point fort ou moyen a toujours une date dans la fenêtre (7 jours passés à 14 jours à venir) : le script le vérifie.

**Raisons pour lesquelles un fait compte peu** (champ `pourquoi`, dit simplement) :
1. **déjà dans les prix** : l'événement est attendu à plus de 80 % environ ; une décision attendue fait peu bouger la devise (Fed, IFDP 2017, section 2) ;
2. **conforme aux attentes** : la donnée est sortie au niveau du consensus ;
3. **déjà digéré** : le fait a plus d'une semaine et le marché a déjà réagi ;
4. **trop lointain** : son effet se joue au-delà de 14 jours ; il nourrit le fond, pas le court terme ;
5. **touche les deux côtés** : il joue autant sur l'autre devise de la paire ou sur tout le panier ;
6. **écrasé par plus fort** : un autre point, plus fort, va en sens inverse ;
7. **opinion seule** : un avis sans chiffre ni fait nouveau, ou une seule source.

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
