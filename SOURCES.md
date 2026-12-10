# SOURCES

Légende : ✅ vérifiée ou déjà utilisée avec succès · 🔸 adresse connue, pas encore testée depuis le bot · ⛔ bloque le bot.

Si une adresse 🔸 ne répond pas, ne la contourne pas : cherche la bonne page avec `site:<domaine>`, puis passe à une agence de presse. Note dans `journal.md` les adresses qui marchent ou non, pour qu'on mette ce fichier à jour.

## 1. Données chiffrées lues par les scripts

| Donnée | Source | Statut |
|---|---|---|
| Taux de change de référence (EUR contre USD, JPY, GBP, CHF, CAD, AUD, NZD), quotidien vers 16 h | BCE : `https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml` | ✅ |
| Positionnement (Traders in Financial Futures, leveraged funds) | API publique `publicreporting.cftc.gov`, puis secours : rapport texte `https://www.cftc.gov/dea/futures/financial_lf.htm`. Données du mardi, publiées le vendredi. | 🔸 (le script bascule seul sur le secours) |

| Moteurs de marché (taux US 2 ans `DGS2`, S&P 500 `SP500`, VIX `VIXCLS`, pétrole WTI `DCOILWTICO`) | FRED, Fed de Saint-Louis : `https://fred.stlouisfed.org/graph/fredgraph.csv?id=<code>` (sans clé) | 🔸 |
| Calendrier (heure, importance, consensus, précédent ; pas le chiffre publié) | Forex Factory, flux public : `https://nfs.faireconomy.media/ff_calendar_thisweek.json` (et `…nextweek.json`) | ✅ (thisweek lu le 10/12/2026) |
| Taux de change, historique complet (pour `valeur.py`) | BCE : `https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip` | 🔸 |
| Rendements souverains à 2 ans (pour `valeur.py`) | USD : FRED `DGS2` · EUR : API de la BCE (courbe AAA) · JPY : ministère des Finances (`jgbcme_all.csv`) · CAD : Banque du Canada, Valet · AUD : RBA, tableau F2 · GBP : Banque d'Angleterre (série à vérifier : le script utilise pour l'instant le 5 ans) · CHF : BNS, portail de données (à vérifier) · NZD : RBNZ, tableau B2 clôture quotidienne (`hb2-daily-close.xlsx`, peut refuser le bot). Pente : les mêmes sources pour le 10 ans (FRED `DGS10`, BCE `SR_10Y`, MOF `10Y`, Valet `BD.CDN.10YR.DQ.YLD`, RBA `FCMYGBAG10`, BoE `IUDMNZC`). Adresses dans `scripts/valeur.py`, corrections dans `sources_taux2a.json`. | 🔸 (tester avec `valeur.py --sources`) |

## 2. Probabilités de taux (prochaine réunion et chemin à 6 mois)

1. **CME FedWatch** (Fed) : probabilités tirées des contrats à terme sur les Fed funds, avec les valeurs actuelles, d'il y a 1 jour, 1 semaine et 1 mois (« Current », « 1D », « 1W », « 1M »). ✅ Source officielle de la bourse CME. Conditions d'utilisation restrictives : relève les chiffres, ne copie pas les tableaux.
2. **ASX RBA Rate Tracker** (RBA) : `https://www.asx.com.au/markets/trade-our-derivatives-market/futures-market/rba-rate-tracker` ✅ Source officielle de la bourse australienne, calculée à partir des contrats à terme sur le taux interbancaire à 30 jours et mise à jour chaque jour. Sa méthode simple est parfois critiquée : préfère-la quand même à une estimation.
3. **rateprobability.com** (BCE, BoE, BoJ, BoC, et Fed ou RBA en secours) : probabilités tirées des swaps OIS, toutes les réunions sur 12 mois. Gratuit, recalculé 3 fois par jour. Pages : `/fed`, `/ecb`, `/boe`, `/boj`, `/boc`, `/rba` (✅ visibles dans les résultats de recherche). La BNS et la RBNZ semblent réservées à l'offre payante (🔸). Le site bloque parfois les outils automatiques : dans ce cas, une recherche web « rateprobability <banque> » affiche souvent le tableau. Conditions d'utilisation non vérifiées : usage personnel, relevé des chiffres seulement, toujours citer la source.
4. **investingLive** publie souvent ce que price le marché pour chaque banque centrale (points de base d'ici la fin de l'année, probabilité de la prochaine réunion), souvent d'après LSEG ou Bloomberg. Bon secours quotidien quand rateprobability ne répond pas.
5. **Probabilité citée par une banque ou une agence** (ING Think, Reuters via la presse, etc.), avec sa date. C'est souvent la seule option pour la BNS et la RBNZ.

Une probabilité de plus de 3 jours ne s'affiche pas comme actuelle : cherche plus récent (investingLive, presse) ou écris sa date.

Ce site ne donne pas de valeurs passées : pour les banques autres que la Fed, les comparaisons à 1 jour, 1 semaine et 1 mois viennent de l'historique du bot (`taux.csv`), enregistré automatiquement à chaque passage. En attendant qu'il se remplisse, le rattrapage par la presse (CONSIGNE, étape 5) donne des valeurs approximatives, marquées « presse ≈ ».

Piste non utilisée pour l'instant : la Banque d'Angleterre publie chaque jour sa courbe OIS (taux SONIA), avec ses archives, sur sa page « Yield curves ». On pourrait en tirer des probabilités BoE passées, mais la courbe est lissée, ce qui brouille la réunion exacte, et le format du fichier n'a pas été vérifié.

## 3. Banques centrales

| Banque | Communiqués | Flux RSS | Statut |
|---|---|---|---|
| Fed | `https://www.federalreserve.gov/newsevents/pressreleases.htm` | `https://www.federalreserve.gov/feeds/press_all.xml` | 🔸 |
| BCE | `https://www.ecb.europa.eu/press/pr/html/index.en.html` | `https://www.ecb.europa.eu/rss/press.html` | ⛔ pages lentes ou vides pour le bot, essayer le flux |
| BoE | `https://www.bankofengland.co.uk/news` | `https://www.bankofengland.co.uk/rss/news` | ⛔ page vide pour le bot, essayer le flux |
| BoJ | `https://www.boj.or.jp/en/whatsnew/index.htm` | `https://www.boj.or.jp/en/rss/whatsnew.xml` | ⛔ page vide pour le bot, essayer le flux |
| BNS | `https://www.snb.ch/en/` (rubrique actualités) | — | 🔸 |
| BoC | `https://www.bankofcanada.ca/press/press-releases/` | `https://www.bankofcanada.ca/content_type/press-releases/feed/` | 🔸 |
| RBA | `https://www.rba.gov.au/media-releases/` | `https://www.rba.gov.au/rss/rss-cb-media-releases.xml` | 🔸 |
| RBNZ | `https://www.rbnz.govt.nz/news-and-events` | — | ⛔ accès refusé |

## 4. Instituts statistiques (calendriers de publication)

| Zone | Institut | Calendrier | Statut |
|---|---|---|---|
| États-Unis | BLS (emploi, inflation), BEA (PIB), Census (ventes) | `https://www.bls.gov/schedule/news_release/` | 🔸 |
| Zone euro | Eurostat | `https://ec.europa.eu/eurostat/news/release-calendar` | ⛔ calendrier en erreur 404 |
| Royaume-Uni | ONS | `https://www.ons.gov.uk/releasecalendar` | 🔸 |
| Japon | Statistics Bureau, Cabinet Office | `https://www.stat.go.jp/english/` | 🔸 |
| Suisse | OFS, SECO | `https://www.bfs.admin.ch/` | ⛔ inaccessible au premier passage |
| Canada | Statistique Canada (Le Quotidien) | `https://www150.statcan.gc.ca/n1/dai-quo/index-eng.htm` | 🔸 |
| Australie | ABS | `https://www.abs.gov.au/release-calendar` | 🔸 |
| Nouvelle-Zélande | Stats NZ | `https://www.stats.govt.nz/release-calendar` | ⛔ inaccessible au premier passage |

Les consensus viennent de la presse (agences, investingLive, MarketPulse, ActionForex) au moment de la publication.

## 5. Matières premières et thèmes

- Enchères laitières : Global Dairy Trade, `https://www.globaldairytrade.info` (🔸), ou la presse néo-zélandaise.
- Pétrole, minerai de fer, cuivre, gaz : agences de presse et sites d'analyse, avec date.

## 6. Avis d'analystes

✅ bonnes notes de raisonnement (fournies par l'utilisateur) : Marc Chandler et Stephen Innes sur investing.com (rubrique Analysis). Utilise leurs faits et leurs arguments fondamentaux, jamais leurs indicateurs techniques.

✅ déjà lus par le bot : MUFG Research, ING Think (`think.ing.com`), Scotiabank, CommBank, investing.com (rubrique Analysis), ActionForex, investingLive, MarketPulse, Pound Sterling Live, TMGM et Mitrade (reprises).

⛔ bloquent le bot : fxstreet.com (lire ses reprises ailleurs, en citant l'auteur d'origine), Bloomberg, Morningstar, westpaciq.com.au, juliusbaer.com, babypips.com, talkmarkets.com, abnamro.com.

Payant ou réservé : Capital Economics, finchiefs.com. Ne pas les citer sur la base d'un titre seul.

## 7. Futur (pas encore utilisé)

Taux d'État à 2 ans, pour un indicateur de valorisation courte : Bundesbank (CSV quotidien du Schatz à 2 ans) et Banque du Canada (API Valet, série `BD.CDN.2YR.DQ.YLD`) sont ✅ ; les autres pays restent à trouver.
