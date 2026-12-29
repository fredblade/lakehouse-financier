# Modèle Power BI

Aucun fichier `.pbix` n'est fourni : Power BI Desktop n'a pas été utilisé pour ce projet. Ce document
et [`powerbi/mesures.dax`](../powerbi/mesures.dax) décrivent comment monter le modèle à partir des
fichiers Parquet produits dans `data/powerbi/`. **Les mesures DAX n'ont pas été exécutées** ; seuls
les noms de tables et de colonnes qu'elles utilisent sont vérifiés par un test.

## Importer

1. Lancer le pipeline (`.\run.ps1`), puis ouvrir Power BI Desktop.
2. *Obtenir les données* > *Parquet*, et charger chaque fichier de `data/powerbi/`.
3. Marquer `dim_date` comme table de dates (colonne `date_day`).

## Schéma en étoile

```mermaid
erDiagram
    dim_date ||--o{ fct_transaction : date_key
    dim_client ||--o{ fct_transaction : client_key
    dim_account ||--o{ fct_transaction : account_id
    dim_date ||--o{ fct_loan_monthly : date_key
    dim_client ||--o{ fct_loan_monthly : client_key
    dim_loan ||--o{ fct_loan_monthly : loan_id
    dim_date ||--o{ forecast_daily_volume : date_day
```

Toutes les relations sont de type un-à-plusieurs, à sens de filtre unique, de la dimension vers le fait.
`forecast_daily_volume` se relie à `dim_date` par `date_day`.

Ne pas relier `dim_account` ni `dim_loan` à `dim_client` : cela créerait des chemins de filtre
ambigus. Les faits portent déjà la clé du client.

## Historique des clients

`dim_client` est une dimension à évolution lente de type 2 : un client qui déménage a deux lignes,
et chaque fait pointe vers la version valide au moment de l'événement. Pour compter des clients,
utiliser `client_id`, pas `client_key`.

## Confidentialité

L'export ne contient ni nom, ni courriel, ni date de naissance (seulement une tranche d'âge). Un test
le vérifie.

## Pages de rapport proposées

| Page | Visuels |
|---|---|
| Vue d'ensemble | Cartes : Nb transactions, Sorties, Clients actifs, Encours ; courbe Entrées/Sorties par mois |
| Activité | Sorties par catégorie et par canal ; variation annuelle ; segment et région |
| Risque | Encours et Ratio de prêts en défaut par produit et cote ; Perte attendue |
| Prévision | Courbe Transactions prévues avec les bornes basse et haute |

## Sécurité au niveau des lignes (suggestion)

Un rôle « Directeur régional » avec le filtre DAX `dim_client[region] = "Estrie"` limiterait la vue
à une région. À définir dans *Modélisation* > *Gérer les rôles*.
