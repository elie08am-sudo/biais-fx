# SOURCES

Tout est gratuit et **sans clé**. ✅ réponse lue en direct le 27/12/2026 · ◻ adresse documentée. Au premier passage du bot, le 27/12/2026, 99 sources sur 107 ont répondu. L'état réel de chaque source est dans `sources_etat.json` et sur la page (clic sur l'heure de mise à jour).

Une source qui échoue se corrige dans `sources_corrections.json` (CONSIGNE, étape 3), sans toucher au code.

## 1. Collecte automatique (`scripts/sources.py`)

| Source | Ce qu'on en tire | Échéances | Fréquence | |
|---|---|---|---|---|
| Polymarket, API publique | probabilités de chaque réunion à venir, pour les 8 banques centrales | toutes | continu | ✅ BoJ et BoC lues ; les autres ◻ |
| Kalshi, API publique | contrôle de la Fed | toutes | continu | ✅ l'API, ◻ la série de la Fed |
| FRED (Fed de Saint-Louis), CSV | environ 60 séries : courbe américaine, taux réel, prime de terme, GDPNow, chômage hebdomadaire, emploi, salaires, inflation, ventes, stress, dollar large, pétrole, gaz, cuivre, fer, taux à 3 mois (six pays : ceux de la zone euro et du Royaume-Uni sont arrêtés, remplacés par la BCE et l'OCDE), change réel BRI des 8 pays | toutes | jour à mois | ◻ (format déjà utilisé) |
| BCE | courbe AAA à 2 et 10 ans, stress CISS, fixings | 1 j à 3 m | jour | ◻ |
| Banque d'Angleterre | courbes des gilts et OIS (fichiers zip) | 1 j à 3 m | jour | ✅ les adresses ; pas de mise à jour avant le 4 janvier |
| Banque du Japon, API ouverte en février 2026 | USD/JPY à Tokyo, taux au jour le jour | 1 j à 3 m | jour | ✅ la première, ◻ la seconde |
| Ministère des Finances du Japon | rendements ; achats de titres étrangers par les résidents, chaque semaine | 2 s à 3 m | semaine | ✅ les flux |
| BNS | rendements ; dépôts à vue | 1 j à 3 m | jour, semaine | ✅ les rendements, ◻ les dépôts |
| Banque du Canada (Valet) | rendements, inflation tronquée et médiane, matières premières | toutes | jour à mois | ◻ |
| RBA (tableaux F2, G1, H5, I2) | rendements, inflation, chômage, matières premières | toutes | jour à trimestre | ◻ |
| ONS | inflation, services, chômage, salaires | 1 m à 1 a | mois | ◻ |
| Eurostat | inflation, services, sentiment économique | 1 m à 1 a | mois | ✅ l'inflation, ◻ le sentiment |
| OCDE | inflation et chômage comparables, indicateurs avancés, confiance (8 pays, Chine) | 1 m à 1 a | mois | ✅ les indicateurs avancés, ◻ le reste |
| FMI (DataMapper) | prévisions de croissance, d'inflation, de balance courante, de budget ; parités de pouvoir d'achat | 6 m, 1 a | avril, octobre | ✅ la croissance |
| BRI | taux directeurs des 8 banques | 1 m à 1 a | semaine | ◻ |
| CFTC | position des fonds spéculatifs | 1 s à 3 m | vendredi | ◻ |
| CBOE, OFR | VIX, stress financier mondial | 1 j à 3 m | jour | ◻ |
| Caldara et Iacoviello | indice de risque géopolitique | 1 j à 3 m | semaine | ◻ |
| FMI PortWatch | navires dans le détroit d'Ormuz | 1 j à 1 m | semaine | ◻ |
| GDELT | part des articles sur Ormuz, les droits de douane, l'intervention sur le yen | 1 j à 2 s | jour | ◻ |

Une vingtaine de fils (`sources.py fil`) : FinancialJuice ✅ (100 titres, environ trois jours), investingLive, ActionForex, et les flux de la Fed, de la BCE, de la BoE, de la BoJ, de la BNS, de la BoC, de la RBA, de la RBNZ, de la BRI, du BEA et d'Eurostat ✅ (18 fils ; ceux du BLS et de Statistique Canada refusent le bot).

**Droits.** Les séries sous licence (VIX, S&P 500, prime du haut rendement) sont lues par le bot mais jamais affichées sur la page. Les titres des fils ne sont jamais recopiés.

**Trous connus.** Le rendement néo-zélandais quotidien : la RBNZ refuse les robots, la fiche NZD utilise les moyennes mensuelles. La BNS publie ses rendements avec plusieurs semaines de retard, la RBA avec une à deux semaines : la vraie date est affichée, et le CHF n'a pas de rendement pour les échéances courtes. La volatilité implicite et les risk reversals des options de change, les indices de surprises des banques et les prévisions de change des banques n'ont pas de source gratuite.

## 2. Autres scripts

`donnees.py calendrier` : Forex Factory, flux public (heure, importance, consensus, précédent ; pas le chiffre publié) ✅. `donnees.py bce` et `valeur.py` : fixings de la BCE et rendements ci-dessus.

## 3. Probabilités tirées des marchés à terme (à lire en ligne, meilleures que les marchés de prédiction)

1. **CME FedWatch** (Fed) : relever les chiffres, ne pas copier les tableaux.
2. **ASX RBA Rate Tracker** (RBA) : `https://www.asx.com.au/markets/trade-our-derivatives-market/futures-market/rba-rate-tracker`.
3. **rateprobability.com** : pages `/fed`, `/ecb`, `/boe`, `/boj`, `/boc`, `/rba`. Bloque parfois les outils automatiques.
4. **investingLive** : publie souvent ce que price le marché pour chaque banque.
5. **Atlanta Fed, Market Probability Tracker** : distribution du taux de la Fed, chaque jour.

Une probabilité de plus de cinq jours ne s'affiche pas comme actuelle.

## 4. Sources officielles des faits

| Zone | Banque centrale | Statistiques |
|---|---|---|
| USD | `https://www.federalreserve.gov/newsevents/pressreleases.htm` | `https://www.bls.gov/schedule/news_release/`, BEA, Census |
| EUR | `https://www.ecb.europa.eu/press/pr/html/index.en.html` | Eurostat, Destatis, Insee |
| GBP | `https://www.bankofengland.co.uk/news` | `https://www.ons.gov.uk/releasecalendar` |
| JPY | `https://www.boj.or.jp/en/whatsnew/index.htm` | `https://www.stat.go.jp/english/`, Cabinet Office |
| CHF | `https://www.snb.ch/en/` | OFS, SECO |
| CAD | `https://www.bankofcanada.ca/press/press-releases/` | `https://www150.statcan.gc.ca/n1/dai-quo/index-eng.htm` |
| AUD | `https://www.rba.gov.au/media-releases/` | `https://www.abs.gov.au/release-calendar` |
| NZD | `https://www.rbnz.govt.nz/news-and-events` (refuse souvent le bot) | `https://www.stats.govt.nz/release-calendar` |

Page qui ne charge pas : flux RSS de la banque, puis `site:<domaine>`, puis une agence de presse qui cite le communiqué.

## 5. Presse et analyse

Lues sans problème : investing.com (Analysis), ActionForex, investingLive, MarketPulse, ING Think, MUFG Research, Scotiabank, CommBank, Pound Sterling Live. Elles servent à trouver des faits à vérifier et à comprendre un mécanisme, jamais de preuve.

Bloquent le bot : fxstreet.com, Bloomberg, Morningstar, westpaciq.com.au, juliusbaer.com, babypips.com, abnamro.com.
