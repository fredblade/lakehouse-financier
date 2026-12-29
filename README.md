# Lakehouse financier : Python, Databricks, Snowflake et SQL

Plateforme de données de bout en bout pour **Nordet, une institution financière québécoise fictive** :
ingestion de données bancaires imparfaites, contrôle de la qualité, historique des clients, entrepôt en étoile,
indicateurs de risque et de rentabilité, prévision et rapports.

Toutes les données sur les clients sont **synthétiques**. Les taux de change et le taux directeur sont réels et
proviennent de l'[API Valet de la Banque du Canada](https://www.bankofcanada.ca/valet/docs).

[English summary](README.en.md)

## Le problème

Des indicateurs produits à la main à partir de plusieurs systèmes ne concordent pas (doublons, retards, lignes
mal formées), l'historique des clients s'écrase, et la direction n'a pas de vue prospective. L'analyse complète
(intervenants, options, récits utilisateurs, carnet de produit) est dans
[`docs/analyse-affaires.md`](docs/analyse-affaires.md).

## Architecture

```mermaid
flowchart LR
    subgraph Sources
        S1[Données bancaires synthétiques<br/>CSV et JSON par lot]
        S2[API Valet<br/>Banque du Canada]
    end
    subgraph Databricks["Databricks : préparer (PySpark, Delta Lake)"]
        B[Bronze<br/>données brutes] --> Si[Silver<br/>validation, quarantaine,<br/>MERGE, SCD type 2] --> G[Gold<br/>tables conformes en CAD]
    end
    subgraph Snowflake["Snowflake : servir (DuckDB en local)"]
        R[RAW] --> D[dbt : staging, étoile,<br/>indicateurs, tests]
    end
    S1 --> B
    S2 --> G
    G -->|Parquet| R
    D --> F[Prévision<br/>statsmodels, scikit-learn]
    D --> X[Rapport Excel]
    D --> P[Export Power BI<br/>sans renseignements personnels]
    F --> X
    F --> P
```

Chaque outil a un seul rôle. Les choix et leurs compromis sont expliqués dans
[`docs/architecture.md`](docs/architecture.md).

## Exécuter

Prérequis : Docker Desktop. Aucun compte infonuagique, aucune installation de Java ou de Spark.

```powershell
.\run.ps1             # tout : données, lakehouse, entrepôt, prévision, rapports
.\run.ps1 test        # pytest
.\run.ps1 lint        # ruff et sqlfluff
.\run.ps1 notebook    # réexécuter le carnet d'exploration (après une exécution complète)
```

Si PowerShell refuse le script : `powershell -ExecutionPolicy Bypass -File .\run.ps1`. Sans PowerShell :
`docker compose build` puis `docker compose run --rm pipeline`.

Les sorties sont dans `data/` (rapports, Excel, fichiers Power BI, entrepôt DuckDB). Les tables Delta sont dans
un volume Docker. Pour repartir de zéro : `docker compose down -v` et supprimer `data/`.

Rejouer un seul lot sur les tables existantes :
`docker compose run --rm pipeline python -m nordet.cli lake --batch B005`.

## Résultats mesurés

Exécution complète sur un poste Windows 11 avec Docker : environ 10 minutes.

### Qualité et fiabilité (6 lots)

| Entité | Lignes lues | En quarantaine | Doublons | Chargées |
|---|---:|---:|---:|---:|
| Transactions | 598 376 | 2 398 | 2 102 | 593 876 |
| Versions de clients | 6 040 | 24 | 6 | 6 010 |
| Comptes | 4 520 | 24 | 0 | 4 496 |
| Prêts | 934 | 12 | 0 | 922 |
| États mensuels des prêts | 17 015 | 24 | 6 | 16 985 |

- Les six lots se réconcilient exactement (lus = rejetés + doublons + insérés + mis à jour).
- 911 transactions arrivées en retard ont été acceptées et marquées.
- Rejeu du lot B005 : 18 563 lignes lues, **0 insérée, 0 mise à jour**.
- Les tests vérifient que la quarantaine correspond **exactement** aux anomalies injectées par le générateur.
- `dbt build` : 51 sur 51 (18 modèles, 31 tests de données, 1 test unitaire, 1 table de référence).
- `pytest` : 41 tests réussis.

Exemple de rapport de chargement : [`docs/resultats/run_B001.md`](docs/resultats/run_B001.md).

### Indicateurs (données synthétiques)

- 2 500 clients, 4 842 versions historisées.
- Portefeuille de prêts : 97,0 M$, dont 1,22 % en défaut (90 jours et plus) ; perte attendue de 846 000 $
  (0,87 %).
- Rétention moyenne : 97 % après 6 mois, 93 % après 12 mois, 85 % après 24 mois.
- Rentabilité très concentrée : le premier décile de clients dépasse à lui seul la contribution totale, et le
  dernier décile est déficitaire.

### Prévision du volume quotidien (horizon 28 jours, 12 plis glissants)

| Modèle | MAE | RMSE | MAPE | MASE |
|---|---:|---:|---:|---:|
| Naïf saisonnier (référence) | 99,7 | 185,3 | 15,8 % | 1,15 |
| Holt-Winters | 67,5 | 130,4 | 10,7 % | 0,78 |
| **Régression ridge avec calendrier** | **31,5** | **54,0** | **5,5 %** | **0,36** |

![Prévision](docs/resultats/forecast.png)

La régression est avantagée : les données ont été générées avec les effets de calendrier qu'elle utilise (jours
fériés, jours de paie, saison). Sur des données réelles, l'écart serait sans doute plus faible. Détails et
graphiques dans [le carnet d'exploration](notebooks/analyse/exploration.ipynb).

Rapport de gestion produit par le pipeline :
[`docs/resultats/rapport_gestion.xlsx`](docs/resultats/rapport_gestion.xlsx).

## Qualifications de l'offre : où les voir

| Qualification | Où |
|---|---|
| Analyse des besoins, définition de solutions | [`docs/analyse-affaires.md`](docs/analyse-affaires.md) |
| Qualité des solutions et livrables | `tests/`, `dbt/tests`, `pipeline/quality.py`, réconciliation |
| Conception d'outils et de modules | Paquet `src/nordet`, ligne de commande `nordet` |
| Exploration et analyse de données | `notebooks/analyse/exploration.ipynb`, `dbt/models/marts/analytics` |
| Flux de données et plateformes analytiques | `src/nordet/pipeline` (bronze, silver, gold) |
| Modèles statistiques, comparaison d'approches | `src/nordet/analytics/forecast.py` |
| Python | Tout le paquet |
| Databricks | `databricks.yml`, `resources/`, `notebooks/databricks/` (non déployé) |
| Snowflake | `snowflake/`, cible `snowflake` de dbt (non exécuté) |
| SQL | Modèles dbt : fonctions de fenêtrage, cohortes, millésimes, jointures à date |
| Power BI | [`docs/powerbi.md`](docs/powerbi.md), [`powerbi/mesures.dax`](powerbi/mesures.dax) (mesures non exécutées) |
| Excel | `src/nordet/reporting/excel.py` |
| Automatisation de processus | `run.ps1`, travail Databricks, `.github/workflows/ci.yml` |
| Sécurité, fiabilité | Rôles, masquage, politique réseau, export sans renseignements personnels, chargements rejouables |
| Git et GitHub | Historique en petites étapes, intégration continue |
| Pratiques Agile et Scrum | Récits, critères d'acceptation, carnet par sprints |

Non couverts par ce projet : C#/.NET, JavaScript/TypeScript/Angular, outils d'intelligence artificielle,
Azure DevOps et le déploiement réel sur AWS ou Azure.

## Limites

- **Databricks : pas encore exécuté sur le vrai service.** Le code des tables gérées est testé sur le catalogue
  local de Spark et la structure du bundle est validée avec le schéma JSON de la CLI ; `bundle validate` et
  `bundle deploy` demandent un espace de travail. Étapes : [`docs/deploiement.md`](docs/deploiement.md).
- **Snowflake : pas encore exécuté sur le vrai service.** Les scripts sont analysés par sqlfluff et le projet
  dbt est interprété avec la cible `snowflake`, sans connexion. Mêmes étapes dans le document ci-dessus.
- **Power BI : aucun fichier `.pbix`**, et les mesures DAX n'ont pas été exécutées.
- Le rapport Excel est vérifié par programme (feuilles, formules, totaux) ; son rendu dans Excel n'a pas été
  inspecté.
- Le flux GitHub Actions n'a pas encore tourné sur GitHub.
- Les probabilités de défaut et les pertes en cas de défaut sont des hypothèses illustratives, non calibrées.
- L'entrepôt est rechargé au complet à chaque exécution ; à grande échelle, on passerait à l'incrémental.

## Structure

```
src/nordet/        paquet Python : générateur, sources, pipeline Spark, prévision, rapports
dbt/               modèles, macros et tests SQL (DuckDB et Snowflake)
snowflake/         scripts propres à Snowflake
resources/         travail Databricks (bundle)
notebooks/         carnets Databricks et carnet d'exploration
tests/             pytest
docs/              analyse d'affaires, architecture, déploiement, Power BI, résultats
```

Source des taux : Banque du Canada (API Valet), utilisés selon ses
[conditions d'utilisation](https://www.bankofcanada.ca/terms/) ; les séries sont converties en valeurs
quotidiennes et reportées les jours sans publication. La Banque du Canada ne cautionne pas ce projet.
