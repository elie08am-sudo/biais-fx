# Barroso et Santa-Clara, « Beyond the Carry Trade: Optimal Currency Portfolios »

Journal of Financial and Quantitative Analysis, 2015, vol. 50 n° 5, p. 1037-1056. Version des auteurs (juin 2012), libre d'accès : https://core.ac.uk/download/18460402.pdf. Le texte n'a pas de numéros de page imprimés : les références renvoient aux sections et tableaux.

**Niveau** : recherche académique, test hors échantillon. **Apport** : moyen. Confirme le rôle du différentiel de taux dans le fond et l'absence de pouvoir prédictif du solde courant et du taux de change réel. Ne dit rien de direct sur 7-14 jours.

## Cadre
- 27 pays de l'OCDE plus la zone euro, 13 à 21 devises selon les mois, contre l'USD (sect. 3.1).
- Données mensuelles, contrats à terme à un mois, rééquilibrage mensuel. Estimation sur 1976-1996, test hors échantillon 1996-2011, coefficients réestimés chaque mois (sect. 3.3).
- Les devises sont classées les unes contre les autres : c'est un portefeuille relatif, comme le classement des biais G8 du bot.

## Résultats (tableaux 1 à 4)
- **Différentiel de taux** : le facteur le plus fort. Après coûts de transaction, c'est son **signe** (devise qui rapporte plus ou moins que l'USD) qui tient le mieux, mieux que sa taille (tableau 3, panneau B : ratio de Sharpe 0,57 pour le signe, 0,38 pour la taille).
- **Momentum sur 3 mois** : apporte avant coûts, disparaît après coûts (Sharpe -0,03, tableau 3 B). Les auteurs citent Menkhoff et coauteurs (2012) : peu de profit de momentum sur les devises développées après coûts.
- **Retour à la moyenne sur 5 ans** : faible, à peine significatif (p = 0,05, tableau 2).
- **Solde courant et taux de change réel** : aucun pouvoir prédictif, et le signe est même inverse à l'intuition (tableau 2 : p = 0,25 et 0,65).
- **Risque** : les rendements de la stratégie baissent quand le VIX monte, quand la volatilité des changes monte et quand les tensions de financement interbancaire (TED) montent (tableau 6, t ≈ -4, -2,2 et -2,9). C'est une sensibilité **simultanée**, pas un signal qui prévient à l'avance : tenir compte de ces variables comme conditions n'améliore pas la prévision (tableau 7).
- **Érosion** : plus les fonds spéculatifs ont de capital, plus le rendement baisse (sect. 7). Le carry est une anomalie qui s'arbitre peu à peu.

## Ce que le bot en retient
1. **Fond** : le signe du différentiel de taux à court terme contre l'USD est un élément de fond légitime, sourcé ici à l'horizon d'un mois. Ce n'est pas un moteur de 7-14 jours à lui seul.
2. **Solde courant et parité de pouvoir d'achat** ne sont jamais des points forts ou moyens : aucun pouvoir prédictif même à un mois.
3. **Momentum** : pas ajouté. Il ne tient pas après coûts sur les devises développées, et le bot exclut l'analyse technique.
4. **Régime de risque** : quand le VIX ou la volatilité des changes monte nettement, un point « taux élevés » ne peut pas être fort, car le carry perd justement dans ces moments (tableau 6). Il faut l'appliquer comme une règle de cohérence du moment, pas comme une prévision.

## Limites
Horizon mensuel. Échantillon arrêté en 2011. Effet de levier élevé dans la stratégie testée. Les auteurs reconnaissent eux-mêmes un biais de sélection des variables (note 7).
