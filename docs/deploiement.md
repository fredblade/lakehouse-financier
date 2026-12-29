# Déploiement infonuagique

> **Rien de ce document n'a été exécuté contre un vrai service.** Le code est testé localement et la
> structure du bundle est validée contre le schéma JSON publié par la CLI Databricks, mais aucun espace de
> travail Databricks ni compte Snowflake n'a été utilisé.

## Databricks

Prérequis : un espace de travail avec Unity Catalog et le calcul sans serveur, un catalogue existant, la
[CLI Databricks](https://docs.databricks.com/aws/en/dev-tools/cli/) et `pip`.

```bash
databricks auth login --host https://<votre-espace>.cloud.databricks.com
databricks bundle validate -t dev --var="catalog=<catalogue>"
databricks bundle deploy -t dev --var="catalog=<catalogue>"
databricks bundle run -t dev nordet_medallion --var="catalog=<catalogue>"
```

Le déploiement construit la roue Python, crée le schéma `nordet_files`, son volume et le travail
`nordet_medallion` (planification en pause). Les tables sont créées dans `nordet_bronze`, `nordet_silver` et
`nordet_gold`. En mode développement, Databricks préfixe les ressources du bundle avec le nom d'utilisateur.

La tâche `generate` crée les données synthétiques dans le volume. Si l'accès Internet est bloqué, les taux de
la Banque du Canada viennent de la copie incluse dans le paquet.

Points à vérifier au premier passage : version d'environnement sans serveur (`4` dans
`resources/nordet_job.yml`), droits sur le catalogue, écriture dans le volume.

## Snowflake

Prérequis : un compte (édition Enterprise pour le masquage dynamique) et SnowSQL ou la CLI Snowflake.

1. Générer la paire de clés de l'utilisateur de service :
   ```bash
   openssl genrsa 2048 | openssl pkcs8 -topk8 -v2 aes-256-cbc -inform PEM -out rsa_key.p8
   openssl rsa -in rsa_key.p8 -pubout -out rsa_key.pub
   ```
2. Remplacer `<PUBLIC_KEY_BASE64>` dans `snowflake/02_roles_grants.sql`, puis exécuter les scripts `01` à
   `03` avec les rôles indiqués.
3. Lancer le pipeline localement (ou récupérer l'export du volume Databricks), puis exécuter
   `04_stage_and_raw.sql` et `05_copy_into.sql`.
4. Construire les modèles :
   ```bash
   export SNOWFLAKE_ACCOUNT=<organisation-compte>
   export SNOWFLAKE_USER=nordet_dbt
   export SNOWFLAKE_PRIVATE_KEY_PATH=/chemin/rsa_key.p8
   export SNOWFLAKE_PRIVATE_KEY_PASSPHRASE=...
   dbt build --project-dir dbt --profiles-dir dbt --target snowflake
   ```
5. Exécuter `06_monitoring_network.sql` (adapter la plage d'adresses) et `07_checks.sql`.

La liaison automatique entre le travail Databricks et Snowflake (dépôt de l'export dans un stockage objet
commun, puis stage externe ou Snowpipe) n'est pas construite : ce serait la prochaine étape.
