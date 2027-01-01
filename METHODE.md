# MÉTHODE d'analyse

Chaque règle indique sa source, ou porte la mention **convention personnelle** quand c'est un choix de ce système.

## 1. Ce qu'est un biais

- **Définition** : la force attendue d'une devise face aux 7 autres, sur une échéance donnée (de 1 jour à 1 an). *Convention personnelle.*
- **Conséquence arithmétique** : chaque paire compte deux fois, une fois dans chaque sens. Sur les 8 devises, les biais se compensent donc. Le calcul du score le garantit : il est centré sur les 8.
- **Score** : de −100 à +100, calculé par le script (section 4 ter). La somme des 8 scores d'une échéance vaut zéro : il y a toujours une devise la plus forte et une plus faible. La taille des scores dit si l'écart entre elles veut dire quelque chose.
- **Échelle** : le score donne un des sept degrés, neutre sous 8, faiblement de 8 à 27, haussier ou baissier de 28 à 55, fortement à partir de 56. Fortement haussier (+3) · Haussier (+2) · Faiblement haussier (+1) · Neutre (0) · Faiblement baissier (−1) · Baissier (−2) · Fortement baissier (−3).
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

Donc à 75 %, l'événement n'est pas « sans intérêt » : il reste 25 % à gagner d'ici la réunion si les données vont dans le bon sens, et un risque fort s'il n'a pas lieu. Ce qui compte : le **sens dans lequel la probabilité bouge** (de 50 à 75 % en une semaine, c'est un soutien en cours), et ce qui peut encore la faire bouger. « Déjà dans les prix » ne vaut que **au-dessus de 90 %**, quand il ne reste presque rien à intégrer.

## 2 bis. Deux couches : le fond et le court terme

Les banques séparent leurs vues de fond (prévisions trimestrielles, notes mensuelles) de leurs vues tactiques (notes quotidiennes et hebdomadaires, comme les FX Daily d'ING). Le bot fait de même, en deux couches :

- **Le fond (1 à 3 mois)** : le cycle de la banque centrale et l'écart entre ce qu'elle dit et ce que le marché price sur 6 à 12 mois ; la tendance des données sur 3 à 6 mois, révisions comprises ; le régime de risque ; les matières premières et les termes de l'échange ; la politique et le budget ; le positionnement. Il change rarement.
- **Le court terme (1 à 14 jours)** : les faits nouveaux, les rendez-vous à venir dans l'ordre, ce qui est pricé avant chacun, ce qui surprendrait, et de quel côté penche le risque.

**Combinaison** (*convention personnelle*) : la grille garde ces couches séparées. Le fond vit dans les cases de 1 mois à 1 an, le court terme dans celles de 1 jour à 2 semaines. Une case courte peut contredire une case longue, à condition de nommer l'événement qui l'explique : la page le signale (« Échéances opposées »).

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
- l'effet de panier peut créer de faux liens (l'euro peut sembler suivre le pétrole parce que le dollar canadien bouge) : si le mécanisme n'est pas dans la fiche de la devise, ne le retiens pas ;
- les taux à 2 ans des autres pays ne sont pas dans ce calcul : les écarts de taux propres à chaque devise se lisent dans sa fiche de données et dans `valeur.py` ;
- les moteurs propres à une devise (budget, élection, intervention, enchères laitières, minerai de fer) ne sont pas dans le calcul : c'est à Claude de les repérer dans l'actualité.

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

Pour chaque devise, avant de décider, pose le meilleur argument haussier et le meilleur argument baissier, puis pourquoi ta décision l'emporte. Le dossier doit permettre de répondre à « pourquoi pas plus haut ? » et à « pourquoi pas plus bas ? » (champs `pas_plus_haut` et `pas_plus_bas`), et aux objections les plus fortes. *Convention personnelle.*

## 4 bis. Le poids des points, et pourquoi certains comptent peu

*Grille de convention personnelle, construite sur le principe de la section 2 (ce qui est pricé contre ce qui surprendrait).*

**Ce qui est un point.** À court terme, une devise bouge quand ce que le marché attend change. Cela arrive à un **rendez-vous** (une donnée, une réunion, un discours) ou par un **choc** (risque, politique, matières premières). Un point doit donc être un fait relié à un de ces moments. Une opinion d'analyste n'est pas un point : elle résume des faits que le marché connaît déjà ; elle va dans les avis. Un fait lent (factures d'énergie, budget, salaires sur un an) agit par la banque centrale et par l'inflation des mois suivants. Il nourrit le **fond**, et ne devient un point de court terme que le jour où une donnée ou une réunion le teste.

**Le barème** *(convention personnelle, appliquée par `scripts/page.py`)* : fort = 3, moyen = 2, faible = 1, nul = 0, **plafond de 3 par canal et par sens** (plusieurs faits qui agissent par le même canal ne comptent pas plus qu'un fait fort). Solde = poids pour − poids contre. Le même barème sert à toutes les échéances :

| Solde (valeur absolue) | 0 ou 1 | 2 ou 3 | 4 à 6 | 7 et plus |
|---|---|---|---|---|
| Niveau | Neutre | Faiblement | Haussier ou baissier | Fortement |

Depuis le 27/12/2026, ce solde ne donne plus le niveau à lui seul : il vaut 8 points par unité dans le score (section 4 ter). Le tableau reste vrai quand les mesures sont à zéro.

Ce que « fort » veut dire dépend de l'échéance : le fait doit pouvoir déplacer à lui seul ce que le marché attend **pendant la durée de la case**. Une surprise d'inflation est forte à 1 semaine et faible à 1 an ; un changement de cycle d'une banque centrale est l'inverse.

**Poids d'un point haussier ou baissier :**
- **fort** : a déjà déplacé, ou peut déplacer à lui seul, ce que le marché attend pendant la durée de la case. Une surprise ou un changement de ton d'une banque centrale, un écart net entre ce qu'elle annonce et ce que price le marché à la veille de sa réunion, une donnée majeure nettement hors consensus, un choc de risque, une intervention, ou le moteur dominant avec un lien fort qui vient de bouger ;
- **moyen** : va dans le sens indiqué et sera testé par un rendez-vous dans la fenêtre, mais il est en partie pricé, ou son lien avec la devise est moyen ;
- **faible** : réel, mais secondaire pour cet horizon (il nourrit surtout le fond).

Précisions tirées des lectures (`connaissances/lectures/`) : une deuxième ou troisième estimation du PIB est un point faible sauf révision nettement hors consensus ; dans un rapport d'emploi, ce que font les salaires pèse plus pour la banque centrale que le nombre d'emplois.

Tirées de Barroso et Santa-Clara (JFQA 2015, tableaux 2, 3 et 6 ; fiche `barroso-santa-clara-2015-carry.md`) :
- le solde courant et le taux de change réel (parité de pouvoir d'achat) n'ont aucun pouvoir prédictif, même à un mois : toujours un point faible jusqu'à 3 mois. À 6 mois et 1 an, un écart de change réel peut être moyen (Rogoff, section 6 bis), le solde courant reste faible ;
- dans le fond, c'est le signe du différentiel de taux contre l'USD qui compte le plus, plus que sa taille ;
- quand le VIX ou la volatilité des changes monte nettement pendant la semaine, un point « taux élevés, la devise attire le carry » ne peut pas être fort : les rendements du carry baissent justement dans ces moments. C'est une sensibilité simultanée, pas un signal avancé.

Un point fort ou moyen a toujours un moment où il agit pendant la durée de la case : un rendez-vous, une décision, une tendance de prix ou de pricing en cours.

**Raisons pour lesquelles un fait compte peu** (champ `pourquoi`, dit simplement) :
1. **déjà dans les prix** : l'événement est attendu à plus de 80 % environ ; une décision attendue fait peu bouger la devise (Fed, IFDP 2017, section 2) ;
2. **conforme aux attentes** : la donnée est sortie au niveau du consensus ;
3. **déjà digéré** : le fait a plus d'une semaine et le marché a déjà réagi ;
4. **trop lointain** : son effet se joue au-delà de 14 jours ; il nourrit le fond, pas le court terme ;
5. **touche les deux côtés** : il joue autant sur l'autre devise de la paire ou sur tout le panier ;
6. **écrasé par plus fort** : un autre point, plus fort, va en sens inverse ;
7. **opinion seule** : un avis sans chiffre ni fait nouveau, ou une seule source.

## 4 ter. Le score : mesures et faits

**Pourquoi.** Jusqu'au 27/12/2026, un biais était un solde de faits arrondi à un degré. Un solde de 0 ou 1 donnait « neutre » : 33 cases sur 56 au premier passage, dont presque toutes celles de 1 jour à 2 semaines. Le neutre cachait qui était un peu plus fort que qui. Une fiche de score par facteurs ne s'arrondit pas et se classe.

**Pratique suivie.** ING note chaque facteur en écarts types puis les additionne pour classer les devises ([ING, fiche de score FX](https://think.ing.com/articles/road-to-recovery-which-currencies-to-back-on-the-path-out-of-lockdown/)). State Street classe chaque devise du G10 selon des modèles tactiques et de fond ([State Street, commentaire mensuel](https://www.ssga.com/il/en_gb/institutional/insights/currency-commentary-february-2026)). MUFG tient un score par durée de détention ([MUFG, 22/10/2026](https://www.mufgresearch.com/fx/fx-quant-what-fx-signals-are-winning-22-october-2026/)).

**Score = mesures (±50 au plus) + faits (±50 au plus), le tout centré sur les 8 devises.**

- **Mesures** (`scripts/mesures.py`, aucun jugement du bot). Chaque mesure compare les 8 devises en écarts types bornés à ±2, avec un plancher qui évite de grossir des écarts minuscules.
- **Faits** (jugés par le bot) : 8 points par unité de solde (section 4 bis). Ils disent ce qu'une série ne voit pas : une décision, un discours, une surprise, un rendez-vous, un choc. Un fait tiré d'une donnée déjà mesurée à la même échéance est affiché, mais ne compte pas une seconde fois.

| Mesure | Échéances | Sens | Appui |
|---|---|---|---|
| Taux à 2 ans, variation (1 semaine, 1 mois, 3 mois) | 1 jour à 3 mois | hausse relative = plus forte | [Ang et Chen, 2010](https://drupalgsb-test.paas.cc.columbia.edu/sites/default/files-efs/pubfiles/3957/Yield%20Cuve%20Predictors%20of%20Foreign%20Exchange%20Returns.pdf) |
| Pricing de la banque centrale, variation sur une semaine | 1 jour à 2 semaines | hausse = plus forte | section 2 |
| Mouvements de taux attendus | 1 à 6 mois | plus de hausses = plus forte | section 2 bis |
| Taux directeur (portage) | 1 semaine à 1 an | plus haut = plus forte | Barroso et Santa-Clara, 2015 |
| Pente de la courbe | 1 à 6 mois | plus pentue = plus faible | [Chen et Tsang, 2013](https://faculty.washington.edu/yuchin/Papers/CT1v3.pdf) |
| Climat de risque (VIX) | 1 jour à 1 mois | VIX en baisse : AUD, NZD, CAD, GBP ; en hausse : JPY, CHF, USD | fiches des devises ; Ranaldo et Söderlind, 2010 * |
| Pétrole ; fer et cuivre | 1 jour à 3 mois ; 1 et 3 mois | pour le CAD, contre JPY et EUR ; pour l'AUD | Chen et Rogoff, 2003 * ; Ferraro, Rogoff et Rossi, 2015 * |
| Écart à la juste valeur | 1 semaine à 1 mois | retour vers le modèle | section 3 ter |
| Position extrême des fonds | 2 semaines, 1 mois | contre la foule, seulement au-dessus du centile 90 ou sous 10 | section 3 |
| Inflation sous-jacente | 3 et 6 mois | plus haute = plus forte | Molodtsova et Papell, 2009 * |
| Chômage, confiance, indicateur avancé : tendance sur 3 mois | 1 mois à 1 an | amélioration relative = plus forte | Dahlquist et Hasseltoft, 2020 * |
| Croissance prévue | 6 mois, 1 an | plus haute = plus forte | section 6 bis |
| Change réel ; parité de pouvoir d'achat | 6 mois et 1 an ; 1 an | devise bon marché = plus forte | Menkhoff et al., 2017 * ; Rogoff, 1996 |

\* Référence connue, non rouverte lors de l'écriture de ce tableau.

*Conventions personnelles* : les poids (1 ou ½), les planchers, les sensibilités au risque et au pétrole, l'échelle (22 points pour un écart type de la somme), les plafonds, les seuils des degrés. Ils sont fixés d'avance et **jamais ajustés sur le résultat du test** (section 7), sinon le test ne prouverait plus rien. La tendance du cours, que les banques comptent souvent, est exclue : ce système est fondamental.

**Trois précautions.** Une mesure absente pour une devise compte zéro. S'il manque trop de mesures, le score est réduit, pas gonflé. Un degré ne change que si le score passe le seuil de 3 points.

## 5. Stabilité (anti-bruit)

*Convention personnelle*, pour éviter qu'un passage contredise le précédent sans raison :
- Le score bouge seul avec les mesures. Ce qui suit vaut pour **les faits** : hors revue complète, garde leurs poids, sauf :
  1. un fait nouveau, daté et important (décision ou changement de ton d'une banque centrale, surprise nette sur une donnée majeure, choc géopolitique, intervention) ;
  2. un changement net de ce que le marché price (par exemple une probabilité de prochaine réunion qui bouge de plus de 20 points, ou un chemin à 6 mois qui bouge de plus de 15 pb) ;
  3. une bascule de la majorité des avis, sur au moins 5 organisations.
- Un mouvement de prix seul ne suffit jamais.
- Une attente avant un événement ne change rien : seul le résultat publié compte.
- Un week-end sans fait nouveau ne change rien.
- Pas de deuxième changement de camp pour une même devise le même jour, sauf décision de banque centrale ou fait officiel nouveau.
- Au moindre doute, ne change rien. **Mais** après une vraie surprise contraire au biais, ne reste pas figé : réévalue.
- Pendant les fêtes de fin d'année, la liquidité est faible : n'y change de camp que sur un fait officiel majeur. Cela veut dire **garder les faits en place** : une faible liquidité n'est pas un argument.

## 6. Les avis d'analystes

Ils montrent ce que le marché pense déjà ; ils ne prouvent rien. Les études sur la précision des prévisionnistes de change sont mitigées : sur la couronne suédoise, aucun participant régulier ne bat nettement l'hypothèse d'un cours inchangé ([Örebro, 2023](https://www.oru.se/globalassets/oru-sv/institutioner/hh/workingpapers/workingpapers2023/wp-2-2023.pdf)) ; au Chili, les résultats dépendent de l'enquête et de la référence choisie ([MPRA 90432](https://mpra.ub.uni-muenchen.de/90432/1/MPRA_paper_90432.pdf)). Aucune de ces études ne porte sur 1-2 semaines et le G8.

Un biais contre la majorité des avis est permis, mais il doit être justifié, et le message doit le dire.

## 6 bis. Les échéances de la grille

Chaque échéance reprend un type de publication que les desks produisent réellement. Le raisonnement change d'une échéance à l'autre, l'échelle et le barème restent les mêmes.

| Échéance | Pratique de référence | Ce qui pèse | Rythme |
|---|---|---|---|
| 1 jour | Notes du matin des banques (par exemple les FX Daily d'ING) | Les rendez-vous du jour et ce que price le marché avant chacun ; les nouvelles de la nuit (fils FinancialJuice et investingLive) ; la réaction déjà vue en Asie | chaque passage |
| 1 et 2 semaines | Notes hebdomadaires (FX Weekly de MUFG, par exemple) | Ce qui est pricé avant chaque rendez-vous et ce qui surprendrait ; ce que les fonds possèdent déjà ; la variation du taux à 2 ans | chaque passage |
| 1 et 3 mois | Notes mensuelles (FX Talking d'ING, par exemple) | Le cycle de la banque centrale contre ce qui est pricé sur 6 à 12 mois ; la tendance des données sur 3 à 6 mois ; le régime de risque ; les termes de l'échange ; le signe de l'écart de taux contre l'USD (Barroso et Santa-Clara, 2015) ; un positionnement extrême | le dimanche soir, ou après une décision de la banque centrale de la devise |
| 6 mois et 1 an | Prévisions trimestrielles et perspectives annuelles des banques | La divergence des cycles de taux sur 12 mois ; l'écart de croissance ; la valorisation (point moyen au plus : un écart de parité de pouvoir d'achat ne se résorbe qu'à moitié en 3 à 5 ans d'après Rogoff, 1996) | le premier dimanche du mois, ou après un changement de régime |

Règles :
- **À 1 jour**, sans rendez-vous ni nouvelle de la nuit, les faits valent zéro et les mesures décident seules : le classement existe, avec de petits scores. Le mouvement de la veille n'est jamais une raison (section 5).
- **Au-delà de 3 mois**, aucun fait de la semaine n'est un point fort, sauf s'il change le cycle d'une banque centrale (premier geste d'un nouveau cycle, changement de mandat, intervention).
- **Écart entre échéances** : un biais à 1 jour opposé de 3 crans ou plus au biais à 1 mois doit nommer, dans `resume`, l'événement du jour qui le justifie.
- **Plus loin n'est pas plus sûr.** Les prévisions de change à 6 mois et 1 an battent rarement une marche aléatoire (Meese et Rogoff, 1983). Ces cases servent à situer le fond, pas à promettre une direction. Chaque case est enregistrée dans `grille_historique.csv` pour mesurer plus tard la réussite par échéance.

## 6 ter. Lire les données collectées

La collecte (`scripts/sources.py`) donne pour chaque indicateur la valeur, sa date, ses variations, son centile sur cinq ans et, pour 16 familles, le rang parmi les 8 devises et l'écart à la moyenne des 7 autres.

- **Le niveau dit le régime, la variation dit la direction, l'écart aux autres dit le biais.** Une inflation à 3 % qui baisse moins vite qu'ailleurs soutient sa devise.
- **Pricing.** Points de base attendus à chaque réunion = somme (probabilité × taille du mouvement), cumulés d'une réunion à l'autre. Les probabilités viennent de marchés de prédiction (Polymarket) : gratuites et quotidiennes, mais moins liquides que les contrats à terme. Sous 20 000 $ échangés, la cotation est marquée « peu liquide » (*convention personnelle*) et ne porte pas un fait fort. L'issue « ou plus » est comptée à sa valeur minimale.
- **Change réel et parité de pouvoir d'achat.** Un écart extrême (plus de 15 % au change réel, *convention personnelle*) est un argument à 1 an, moyen au plus, inutile avant 6 mois. Le solde courant est toujours faible (section 4 bis, Barroso et Santa-Clara).
- **Positions des fonds.** Le signe d'abord (acheteurs ou vendeurs), le centile ensuite. Au-dessus de 90 ou sous 10, le risque est du côté du débouclage.
- **Flux japonais.** Des achats nets d'obligations étrangères par les résidents pèsent sur le yen, des ventes le soutiennent ; cumul de quatre semaines pour lisser.
- **Dépôts à vue de la BNS.** Une hausse nette et continue suggère des achats de devises par la BNS, une baisse des ventes. C'est un indice, pas une preuve : d'autres opérations les font bouger.
- **Attention des médias (GDELT).** Mesure ce dont on parle, pas ce qui arrive. Elle sert à repérer un thème, jamais à justifier un biais seule.
- **Indicateurs avancés de l'OCDE.** 100 est la tendance de long terme. C'est la pente sur 3 mois qui compte. Ils sont révisés.
- **Ce qui manque**, faute de source gratuite : la volatilité implicite et les risk reversals des options de change, les indices de surprises des banques, le consensus des prévisions de change, un rendement néo-zélandais quotidien. Ne fais pas comme si tu les avais.

## 7. Mesurer si ça marche

Le système ne promet pas de battre le hasard ; il doit pouvoir montrer s'il échoue. L'onglet Journal compare chaque biais au mouvement qui l'a suivi. Calcul : `scripts/journal.py`, refait à l'identique dans la page.

**Ce qui est mesuré**
- **Le mouvement** : la variation de la devise face à la moyenne des 7 autres, entre deux fixings de la BCE. Ces fixings datent de 14 h 10 environ ([BCE](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html)).
- **Jamais avant la décision.** Un biais écrit avant 14 h compte à partir du fixing du jour ; écrit après, à partir du suivant. Sinon, il serait jugé en partie sur un mouvement déjà connu.
- **Chaque échéance sur sa durée**, par périodes qui ne se recouvrent pas : jour, semaine (lundi à lundi), quinzaine, mois, trimestre, semestre, année. C'est le biais en vigueur au début de la période qui est jugé. S'il change en route, le registre le montre, et le cumul le suit.

**Comment c'est noté**
- **Dans le sens ou contre** : le signe seul. C'est la « précision directionnelle » utilisée pour juger les prévisions de change, comparée au hasard ([Pincheira et Neumann, 2018](https://mpra.ub.uni-muenchen.de/90432/1/MPRA_paper_90432.pdf)).
- **Corrélation de rang** entre les 8 biais et les 8 mouvements d'une période : le « coefficient d'information » des gérants quantitatifs (Grinold et Kahn). 0 veut dire aucun lien, 1 un classement parfait. En pratique, même de bons modèles restent bas.
- **Référence naïve** : même sens que la période précédente. *Convention personnelle.* Un biais qui ne fait pas mieux n'apporte rien.
- **Intervalle à 95 %**, à partir de 5 périodes closes. Une période compte comme une seule observation groupée : les 8 devises d'une même semaine bougent ensemble, ce ne sont pas 8 paris indépendants. S'il contient 50 %, le résultat ne se distingue pas du hasard.
- **Neutre** : jugé à part. Il est pris en défaut quand la devise bouge plus que son mouvement normal sur cette durée (écart type des 120 derniers fixings). *Convention personnelle.*
- **Cumul** : le mouvement quotidien dans le sens du biais, moyenne des devises non neutres. Ni frais, ni swap, ni taille de position : ce n'est pas un résultat de trading.

**Les mesures, rejouées sur dix ans** (`site/test.json`, une fois par semaine). Le script recalcule les mesures dont l'historique existe à chaque date passée, avec les seules données déjà publiées ce jour-là, et compare au mouvement qui a suivi. Il manque le pricing, la juste valeur et les prévisions, et certaines séries ont été révisées depuis : le résultat est un ordre de grandeur. Un classement existe toujours ; ce test dit s'il vaut mieux que le hasard, échéance par échéance. À 1 jour, s'attendre à très peu.

**Premier résultat (28/12/2026).** Mesures seules, depuis septembre 2016 : 50,0 % dans le bon sens à 1 jour, 50,0 % à 1 semaine, 48,9 % à 2 semaines, 50,0 % à 1 mois, 52,5 % à 3 mois, 45,3 % à 6 mois. Tous les intervalles contiennent 50 % : **les mesures seules ne battent pas le hasard**. Elles rangent les arguments, elles ne prédisent pas. Les poids ne sont pas retouchés pour autant : les ajuster sur ce test fabriquerait un bon chiffre sans valeur. Ce qui reste à juger, en direct, est la part des faits.

**Mesure par mesure** (`seules` dans `site/test.json`). Chaque mesure est aussi jugée seule : part des devises bien orientées, et corrélation de rang moyenne avec le mouvement qui suit. Elle ne ressort sur la page (« Ce qui marche ») que si l'effet dépasse 2,5 erreurs types **et** garde son signe sur les deux moitiés du passé. Sur des données tirées au hasard, 3 % des cases passent quand même ce filtre : une ou deux cases colorées sur une trentaine ne prouvent rien. Aucun poids ne change d'après ce tableau sans décision du propriétaire.

**Mesures contre faits, en direct** (`m` et `f` dans `site/scores.json`, à côté du score `s`). Les deux moitiés du score sont gardées à chaque passage et jugées séparément, sur les mêmes périodes. C'est la seule façon de savoir si les faits (décisions, discours, surprises) apportent quelque chose que les séries n'ont pas : ils ne peuvent pas être rejoués sur le passé.

**Désaccord.** Quand les mesures et les faits sont de signes contraires et pèsent chacun au moins 8 points, la page le signale à côté du nom de la devise : un score proche de zéro peut venir d'arguments absents ou d'arguments forts qui s'annulent, et ce n'est pas la même chose. Convention personnelle.

**Paliers.** Deux devises à moins de 8 points (un fait faible) ne se départagent pas : la page les réunit en un seul bloc. Convention personnelle.

**Le passé recalculé** (`site/passe.json`, à chaque passage). Les mêmes mesures, pour les 300 derniers fixings, avec les seules données publiées à chaque date. La page s'en sert pour montrer un biais dans le temps avant le 28/12/2026, date du premier score en direct. Ces scores ne contiennent aucun fait.

**Le biais 1 jour et la séance** (`scripts/seance.py`, `site/seance.json`, une fois par semaine). Le biais connu le matin est comparé au mouvement entre deux relevés officiels : la RBA à 16 h à Sydney (6 h à Paris l'hiver, 8 h l'été) et la Fed à midi à New York (18 h à Paris). La page place le résultat en face de la fiabilité que chaque façon de trader demande pour couvrir ses coûts.

**Étude du 28/12/2026** (`etudes/seance_2012_2022.py`, 11 paires, bougies de 15 minutes, 2 400 jours, coût supposé de 0,8 à 2,2 pips). Fiabilité minimale du sens de la séance : 52 % pour tenir de 9 h à 18 h, 53 % avec un stop de 26 pips, 56 % en attendant un repli, 59 % avec un stop de 13 pips et une cible double, 69 % avec une cible égale. Le même biais tenu cinq jours couvre ses coûts dès 50 à 51 %, hors swap. Attendre un repli pour entrer fait manquer 52 % des bons biais et 34 % des mauvais. Rien de ce qui a été essayé ne prédit le sens de la séance : risque et pétrole 50,0 %, veille 49,3 %, nuit 49,8 %, première heure 50,3 %. Deux exceptions apparentes, non retenues : les gros chocs de risque (52,7 %, mais l'effet disparaît sans 2020) et la baisse de l'euro entre 9 h et 14 h, documentée (Breedon et Ranaldo, 2013 ; Krohn, Mueller et Whelan, 2024), passée de 3,5 à 1,4 pip par jour entre les deux moitiés, pour un coût de 0,8. **Décision : pas de module de scalping tant que la bande de fiabilité ne dépasse pas ces seuils.**

**La page scalping** (`site/scalping.html`, `scripts/scalp.py`), à la demande du propriétaire le 28/12/2026, malgré ce résultat ; refaite le 01/01/2027 après sa première semaine. Chaque devise a son biais propre à 1, 2 et 3 jours. Deux ingrédients :

- **Les moteurs du jour** : taux américain à 10 ans, S&P 500, WTI, un relevé par séance, effets fixés par le code. Étude `etudes/moteurs_2012_2022.py` (six paires, taux du Trésor, VIX, WTI ; devise face au panier de sept) : le jour même, le JPY va dans le sens du taux 77 % des jours (84 % au-delà de 7 points de base), le USD 59 % (65 %) ; quand le VIX bouge d'au moins 5 %, le JPY 74 %, l'AUD 72 %, le CAD 69 %, le CHF 64 %, le USD 54 % et le GBP 54 % ; quand le WTI bouge d'au moins 1,5 %, le CAD 70 %, le JPY 63 %, l'EUR 55 %. **La séance suivante : 48 à 53 % partout, aucune ne sort de la marge d'erreur.** D'où la règle : un moteur ne compte que pour sa propre séance, à 1 jour seulement, et les devises sous 59 % ne sont pas comptées. C'est une lecture du présent, pas une prévision. Le S&P 500 remplace le VIX à la relève (±0,5 % et ±1,2 %) : équivalence personnelle.
- **Les événements** des 72 dernières heures de marché (week-ends, 25 décembre et 1er janvier exclus), effet de -3 à 3 ; moitié du poids toutes les 12 heures à 1 jour, 24 à 2 jours, 36 à 3 jours, et moitié encore par jour au-delà de la durée ; même canal et même sens : poids entier, moitié, quart. Le sens d'une surprise sur le change est documenté (Andersen, Bollerslev, Diebold et Vega, 2003 *), mais l'essentiel de l'effet arrive dans les minutes qui suivent ; rien ne prouve qu'il dure un, deux ou trois jours.

Partagé sous 0,1, léger sous 1, net sous 2, fort au-delà. À moins de trois heures de la clôture (17 h à New York), « 1 jour » veut dire la séance suivante. **Conventions personnelles : seuils, poids, demi-vies, dégressivité, et l'écart de 1,5 de la watchlist.**

**Les résultats** (`site/resultats.json`, panneau « Résultats ») : à chaque passage, `publier` note les biais, la watchlist et les cours du relais ; chaque biais est jugé de son heure jusqu'à la clôture visée, face au panier des huit. Le premier biais du matin de chaque séance fait le chiffre principal. Le **témoin** est le premier biais de la semaine laissé tel quel : si les mises à jour ne font pas mieux, elles n'apportent rien. Première semaine (29 au 31/12/2026, trois séances) : 16 justes sur 23 le matin, 15 sur 21 pour le témoin ; en échangeant les devises au hasard, on fait aussi bien 6 à 9 fois sur 100 ; sans le yen et l'euro, 63 % ; quatre paires listées le matin, total proche de zéro avant frais. Rien n'est prouvé. Cours de cette semaine-là reconstitués après coup (Kraken, fixing de la BCE, relevés du relais ; JPY et NZD interpolés).

Le direct (`worker/index.js`) vient d'investingLive et des banques centrales, les cours de Coinbase, la référence du fixing de la BCE ; FinancialJuice passe par son module officiel. Aucune source libre et autorisée trouvée pour suivre les trois moteurs en direct (Stooq interdit les robots, le CBOE refuse) : le bouton « Copier » les ajoute à la watchlist TradingView.

**Relevé du jour.** Les séries officielles du VIX et du pétrole ont un à six jours de retard. Le 28/12/2026 au soir, l'AUD était haussier à 1 jour sur un VIX du 24/12 alors que le VIX venait de prendre 16 %. Le bot relève donc le dernier cours lu, avec sa source (`page.py releve`), et les mesures repartent de là.

**Combien de temps avant de savoir ?** À 1 semaine, il faut plusieurs mois. À 3 mois, plus d'un an. À 1 an, des années.

**Le guide** *(conventions personnelles)*. À chaque passage, `scripts/guide.py` relit les résultats et refait `GUIDE.md`. Il ne réagit pas à une erreur isolée : un biais juste 55 fois sur 100 se trompe 45 fois, et corriger la méthode après chaque erreur revient à apprendre du hasard. Une règle ne naît que d'un motif répété (une devise sous 35 % sur 15 biais ou plus, un canal sous 40 % sur 25, la même cause trois fois en trois mois, des neutres pris en défaut, des biais appuyés qui ne font pas mieux). Elle reste à l'essai jusqu'à 20 observations. Ensuite, elle est gardée si les biais qu'elle concerne atteignent 55 % sans faire moins bien qu'avant, retirée s'ils tombent à 45 % ou se dégradent, ou si 40 observations ne montrent rien. Vingt observations restent peu : une règle « gardée » est utile jusqu'ici, pas prouvée.
