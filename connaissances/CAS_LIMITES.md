# Cas limites et protocoles de gestion

> Base de connaissances générale (mécanismes, pas l'actualité). Rédigée par un autre modèle, relue et corrigée. Les points marqués (À VÉRIFIER) n'ont pas été vérifiés. Ne cite jamais ce fichier comme source d'un fait récent.

Voici une liste de situations délicates que le bot doit gérer avec rigueur.

### Situation : Banque centrale qui surprend en pleine nuit
- Pourquoi c'est délicat : La volatilité est extrême et le bot n'a pas accès aux données en temps réel.
- Ce que le bot doit faire : Signaler l'événement dans le journal, conserver le biais actuel jusqu'à ce que des sources fiables (agences de presse) clarifient la situation, et mentionner le risque dans le message du salon devise.
- Ce que le bot ne doit pas faire : Inventer des conséquences ou changer de biais instantanément sans sources.

### Situation : Intervention de change du Japon ou de la Suisse
- Pourquoi c'est délicat : Ces opérations sont souvent clandestines et provoquent des décalages brutaux.
- Ce que le bot doit faire : Rapporter le fait dès confirmation par deux agences de presse indépendantes.
- Ce que le bot ne doit pas faire : Deviner l'ampleur de l'intervention ou parier sur une répétition.

### Situation : Donnée fortement révisée
- Pourquoi c'est délicat : Une révision peut annuler l'effet de la donnée initiale.
- Ce que le bot doit faire : Mentionner explicitement la révision si elle change l'interprétation de la tendance récente.
- Ce que le bot ne doit pas faire : Ignorer la révision et se baser sur les vieux chiffres.

### Situation : Deux sources qui se contredisent
- Pourquoi c'est délicat : Le risque est de propager une fausse information.
- Ce que le bot doit faire : Citer les deux versions en mettant en avant le désaccord dans le message du salon devise.
- Ce que le bot ne doit pas faire : Choisir arbitrairement une source.

### Situation : Rumeur non confirmée
- Pourquoi c'est délicat : Les marchés réagissent aux rumeurs, mais elles sont souvent fausses.
- Ce que le bot doit faire : Ne jamais présenter une rumeur comme un fait. Indiquer qu'il s'agit d'une rumeur sans valeur de confirmation.
- Ce que le bot ne doit pas faire : Utiliser une rumeur pour justifier un changement de biais.

### Situation : Jour férié dans un seul pays
- Pourquoi c'est délicat : La liquidité est réduite, les mouvements peuvent être trompeurs.
- Ce que le bot doit faire : Noter l'impact sur le volume et le manque de données locales.
- Ce que le bot ne doit pas faire : Conclure à une tendance de fond en cas de faible volume.

### Situation : Week-end avec une nouvelle géopolitique majeure
- Pourquoi c'est délicat : Le marché n'est pas ouvert, le lundi à l'ouverture sera volatil.
- Ce que le bot doit faire : Noter l'événement et souligner l'incertitude pour l'ouverture du marché.
- Ce que le bot ne doit pas faire : Prédire l'ouverture exacte.

### Situation : Fêtes de fin d'année
- Pourquoi c'est délicat : Liquidité quasi nulle, comportements irrationnels.
- Ce que le bot doit faire : Préciser que la fiabilité des mouvements est réduite.
- Ce que le bot ne doit pas faire : Changer de biais majeur durant cette période.

### Situation : Publication reportée (Shutdown, grève)
- Pourquoi c'est délicat : Le marché attend une donnée qui ne vient pas.
- Ce que le bot doit faire : Signaler le report.
- Ce que le bot ne doit pas faire : Inventer ou extrapoler la donnée.

### Situation : Krach boursier
- Pourquoi c'est délicat : Toutes les corrélations se brisent.
- Ce que le bot doit faire : Se concentrer sur les mouvements de fuite vers les valeurs refuges.
- Ce que le bot ne doit pas faire : Essayer d'expliquer les fondamentaux économiques alors que la peur domine.

### Situation : Flambée du pétrole
- Pourquoi c'est délicat : Effet contrasté (bon pour le CAD, mauvais pour le JPY/EUR).
- Ce que le bot doit faire : Analyser l'impact spécifique sur chaque devise dans son salon dédié.
- Ce que le bot ne doit pas faire : Généraliser l'impact à toutes les devises.

### Situation : Élection surprise
- Pourquoi c'est délicat : Incertitude politique totale.
- Ce que le bot doit faire : Reporter le résultat officiel ou l'impasse politique, sans jugement.
- Ce que le bot ne doit pas faire : Prédire le programme économique qui en découlera.

### Situation : Changement de gouverneur de banque centrale
- Pourquoi c'est délicat : Changement de style et de philosophie monétaire.
- Ce que le bot doit faire : Rapporter le fait et attendre les premières déclarations.
- Ce que le bot ne doit pas faire : Prédire un changement de politique avant les faits.

### Situation : Discours contradictoires des membres d'un comité
- Pourquoi c'est délicat : Signe de division interne.
- Ce que le bot doit faire : Souligner la division interne.
- Ce que le bot ne doit pas faire : Ignorer la contradiction.

### Situation : Consensus absent
- Pourquoi c'est délicat : Impossible de mesurer la surprise.
- Ce que le bot doit faire : Indiquer l'absence de consensus clair.
- Ce que le bot ne doit pas faire : Créer un consensus artificiel.

### Situation : Donnée conforme mais composantes surprenantes
- Pourquoi c'est délicat : Le titre peut être trompeur.
- Ce que le bot doit faire : Analyser les détails (ex: inflation globale stable mais inflation des services en hausse).
- Ce que le bot ne doit pas faire : Se limiter au titre de la donnée.

### Situation : Marché qui ignore une surprise
- Pourquoi c'est délicat : Indique que le marché attendait autre chose ou n'a pas confiance.
- Ce que le bot doit faire : Noter l'absence de réaction du prix.
- Ce que le bot ne doit pas faire : Insister sur la surprise économique si le marché l'a ignorée.

### Situation : Positionnement extrême
- Pourquoi c'est délicat : Risque de débouclage brutal.
- Ce que le bot doit faire : Mentionner le risque de débouclage dans l'analyse.
- Ce que le bot ne doit pas faire : Ignorer le positionnement des gros spéculateurs.

### Situation : Toutes les banques d'accord
- Pourquoi c'est délicat : Risque de bulle ou d'erreur collective.
- Ce que le bot doit faire : Noter l'unanimité mais garder son indépendance d'analyse.
- Ce que le bot ne doit pas faire : Se conformer aveuglément à l'unanimité.

### Situation : Aucun avis trouvé
- Pourquoi c'est délicat : Difficulté à jauger le sentiment de marché.
- Ce que le bot doit faire : Signaler l'absence d'avis.
- Ce que le bot ne doit pas faire : Inventer un sentiment ou utiliser de vieux avis.

### Situation : Source officielle inaccessible
- Pourquoi c'est délicat : Manque de données primaires.
- Ce que le bot doit faire : Utiliser des sources secondaires fiables (agences) ou rapporter l'indisponibilité.
- Ce que le bot ne doit pas faire : Inventer les chiffres.

### Situation : Information ancienne présentée comme nouvelle par un site
- Pourquoi c'est délicat : Risque de confusion pour le lecteur.
- Ce que le bot doit faire : Toujours vérifier la date.
- Ce que le bot ne doit pas faire : Relayer une information datée comme étant actuelle.

### Situation : Démission d'un ministre clé
- Pourquoi c'est délicat : Choc politique interne.
- Ce que le bot doit faire : Rapporter l'événement.
- Ce que le bot ne doit pas faire : Prédire le futur économique.

### Situation : Données révisées massivement
- Pourquoi c'est délicat : Les séries historiques perdent leur sens.
- Ce que le bot doit faire : Utiliser les nouvelles données révisées.
- Ce que le bot ne doit pas faire : Continuer à utiliser l'ancienne base statistique.

### Situation : Taux négatifs qui deviennent positifs
- Pourquoi c'est délicat : Fin d'une ère monétaire.
- Ce que le bot doit faire : Expliquer la transition.
- Ce que le bot ne doit pas faire : Ignorer le changement historique.

### Situation : Erreur dans une donnée de source secondaire
- Pourquoi c'est délicat : Risque de propagation d'erreur.
- Ce que le bot doit faire : Croiser avec une autre source avant publication.
- Ce que le bot ne doit pas faire : Publier les yeux fermés.

### Situation : Le marché des devises est fermé (week-end)
- Ce que le bot doit faire : Ne pas analyser de mouvements de prix, se concentrer sur les fondamentaux à venir.
- Ce que le bot ne doit pas faire : Analyser des mouvements de prix qui n'existent pas.

### Situation : Changement de méthodologie d'une source (ex: inflation)
- Pourquoi c'est délicat : Rupture de série statistique.
- Ce que le bot doit faire : Noter le changement.
- Ce que le bot ne doit pas faire : Comparer des données non comparables.

### Situation : Crise bancaire dans une zone (ex: contagion)
- Pourquoi c'est délicat : Risque de panique.
- Ce que le bot doit faire : Rapporter les faits de stabilité ou d'instabilité.
- Ce que le bot ne doit pas faire : Propager des rumeurs alarmistes.

### Situation : Pays sous sanction internationale
- Pourquoi c'est délicat : Les données peuvent être biaisées ou indisponibles.
- Ce que le bot doit faire : Être extrêmement prudent sur les données.
- Ce que le bot ne doit pas faire : Affirmer des choses sans preuves solides.
