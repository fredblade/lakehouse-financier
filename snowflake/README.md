# Scripts Snowflake

**Propres à Snowflake et non exécutés** (aucun compte). Ils sont analysés par sqlfluff (syntaxe seulement).
L'ordre et les rôles requis sont dans [`docs/deploiement.md`](../docs/deploiement.md).

| Script | Contenu |
|---|---|
| `01_database_warehouses.sql` | Base, schémas, deux entrepôts de calcul à arrêt automatique |
| `02_roles_grants.sql` | Rôles à privilèges minimaux, utilisateur de service à paire de clés |
| `03_masking.sql` | Politiques de masquage des noms et courriels |
| `04_stage_and_raw.sql` | Format de fichier, stage interne, tables RAW |
| `05_copy_into.sql` | Dépôt des fichiers et rechargement transactionnel |
| `06_monitoring_network.sql` | Moniteur de crédits et politique réseau |
| `07_checks.sql` | Fraîcheur, historique de chargement, coûts, masquage |

Les modèles en étoile et les requêtes analytiques sont dans `dbt/models` et s'exécutent aussi sur DuckDB.
