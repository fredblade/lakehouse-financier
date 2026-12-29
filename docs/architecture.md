# Architecture et décisions

## Un rôle par outil

| Outil | Rôle unique | Ne fait pas |
|---|---|---|
| Databricks (PySpark, Delta) | Ingérer, valider, dédupliquer, historiser, convertir en CAD | Indicateurs d'affaires |
| Fichiers Parquet « export » | Contrat entre la préparation et l'entrepôt | |
| Snowflake | Entrepôt de service : accès, masquage, calcul | Nettoyage des fichiers |
| dbt | Modèle en étoile, indicateurs, tests SQL | Ingestion |
| Python (statsmodels, scikit-learn) | Prévision | |
| Power BI, Excel | Consultation | Recalcul des règles d'affaires |

En local, DuckDB remplace Snowflake et Spark tourne dans un conteneur.

## Décisions

### Bronze : remplacement atomique par lot
Chaque lot remplace sa propre tranche (`replaceWhere _batch_id = ...`). Rejouer un lot ne duplique rien, et il
n'y a pas de registre de fichiers à garder synchronisé.

### Silver : la réconciliation est une règle, pas un espoir
Pour chaque entité : `lus = rejetés + doublons + insérés + mis à jour`. Si l'égalité est fausse, l'exécution
échoue.

### Historique client dérivé des événements
La table `client_events` garde chaque changement reçu. L'historique de type 2 des clients touchés est
recalculé à partir de ces événements, puis fusionné. Un événement en retard ou rejoué donne ainsi le même
résultat que s'il était arrivé dans l'ordre. Coût : on relit tous les événements des clients touchés.

### Gold incrémental seulement là où ça compte
Les transactions (le gros volume) sont fusionnées par lot. Les petites tables de référence sont réécrites en
entier : plus simple, et sans risque de divergence.

### Export complet vers l'entrepôt
Les tables gold sont exportées en entier et l'entrepôt recharge RAW dans une transaction. C'est suffisant à ce
volume (environ un demi-million de transactions). À plus grande échelle, on passerait à un chargement
incrémental (Snowpipe ou `MERGE` à partir de fichiers par lot) et à des modèles dbt `incremental`.

### Mêmes modèles sur DuckDB et Snowflake
Les différences de dialecte sont dans `dbt/macros/cross_database.sql`. Cela permet de tester le SQL à chaque
commit sans compte infonuagique, mais ne remplace pas un premier passage réel sur Snowflake.

## Fiabilité et sécurité

- Tâches idempotentes : la reprise automatique du travail Databricks est sans danger.
- Une seule exécution à la fois (`max_concurrent_runs: 1`), délai maximal, alerte de durée et courriel en cas
  d'échec.
- Aucun mot de passe : utilisateur de service Snowflake avec paire de clés, clés fournies par variables
  d'environnement.
- Rôles à privilèges minimaux ; l'analyste n'a accès ni à RAW ni à STAGING.
- Politique réseau et moniteur de crédits (scripts Snowflake).
