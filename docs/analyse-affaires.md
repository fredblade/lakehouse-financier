# Analyse d'affaires

> Étude de cas **fictive**. L'institution « Nordet », ses intervenants et ses données sont inventés pour
> démontrer une démarche ; aucune organisation réelle n'est représentée.

## 1. Besoin

L'institution fictive Nordet, une petite institution financière québécoise, produit ses indicateurs à la
main à partir d'extractions des systèmes bancaire, de cartes et de prêts. Trois problèmes en découlent :

1. **Les chiffres ne concordent pas** d'un service à l'autre (doublons, transactions arrivées en retard,
   enregistrements mal formés traités différemment).
2. **L'historique se perd** : quand un client déménage ou change de cote de risque, les anciens rapports
   changent rétroactivement.
3. **La direction n'a pas de vue prospective** du volume de transactions ni du risque du portefeuille.

**Objectif.** Une source unique, fiable et historisée, qui alimente les rapports de direction, l'analyse de
risque et la planification de la capacité.

### Indicateurs de succès

| Indicateur | Cible | Comment on le mesure |
|---|---|---|
| Traçabilité des lignes | 100 % des lignes lues sont chargées, rejetées avec motif ou comptées en doublon | Réconciliation du rapport de chargement |
| Rejeu sans effet de bord | Recharger un lot ne modifie aucune table | Test automatisé |
| Historique client | Aucun chevauchement de versions, une seule version courante | Tests dbt |
| Prévision | Meilleure que la référence naïve sur 12 plis | MAE et MASE du backtest |
| Confidentialité | Aucun renseignement personnel dans l'export Power BI | Test automatisé |

## 2. Intervenants

| Intervenant | Attentes | Utilise |
|---|---|---|
| Direction des finances | Flux de trésorerie, rentabilité | Excel, Power BI |
| Gestion du risque | Prêts en retard, perte attendue, millésimes | Marts de risque |
| Marketing | Rétention, segments | Cohortes |
| Exploitation | Volume prévu pour planifier les effectifs | Prévision |
| Équipe des données | Chargements fiables et rejouables | Rapport de chargement, quarantaine |
| Responsable de la protection des renseignements personnels | Accès minimal, masquage (Loi 25) | Rôles et politiques Snowflake |

## 3. Options étudiées

| Option | Avantages | Inconvénients | Verdict |
|---|---|---|---|
| A. Scripts et classeurs Excel améliorés | Rapide, sans nouvel outil | Pas d'historique fiable, pas de contrôle qualité systématique | Rejetée |
| B. Tout dans Snowflake (chargement et transformations SQL) | Une seule plateforme | Le nettoyage de fichiers hétérogènes et la logique rejouable sont plus difficiles à tester en SQL pur | Possible, non retenue |
| C. Tout dans Databricks (lakehouse et service) | Une seule plateforme | Les analystes SQL et la gouvernance du service sont déjà outillés côté entrepôt dans ce scénario | Possible, non retenue |
| **D. Databricks pour préparer, Snowflake et dbt pour servir** | Chaque outil a un rôle clair ; SQL testé et versionné pour les analystes | Deux plateformes à opérer et à payer ; une copie des données | **Retenue** |

L'option D a un coût réel : deux plateformes. Pour une organisation de cette taille, les options B ou C
seraient défendables. Elle est retenue ici parce que le scénario suppose que les deux sont déjà en place, et
parce qu'elle sépare nettement l'ingénierie des données (fichiers, qualité, historique) de la modélisation
d'affaires (indicateurs).

## 4. Récits utilisateurs

**US-1 (données).** En tant que membre de l'équipe des données, je veux recharger un lot sans créer de
doublons, afin de corriger un incident sans risque.
- Étant donné un lot déjà chargé, quand je le rejoue, alors aucune table ne change.
- Le rapport indique 0 insertion et 0 mise à jour, et la réconciliation reste exacte.

**US-2 (qualité).** En tant que membre de l'équipe des données, je veux voir chaque ligne rejetée avec son
motif, afin de la faire corriger à la source.
- La ligne originale est conservée telle que reçue dans la quarantaine.
- Chaque lot produit un rapport dont les totaux concordent ; sinon, l'exécution échoue.

**US-3 (historique).** En tant qu'analyste du risque, je veux connaître la cote d'un client au moment d'une
transaction, afin de ne pas réécrire le passé.
- Un changement crée une nouvelle version et ferme la précédente.
- Un événement reçu en retard est placé à sa date.

**US-4 (finances).** En tant que directrice des finances, je veux un classeur Excel mensuel avec les flux, le
risque et la rentabilité, afin de le présenter au comité.
- Le classeur contient des graphiques natifs et des totaux par formules.

**US-5 (risque).** En tant que gestionnaire du risque, je veux l'encours en retard et la perte attendue par
produit et par cote, afin d'ajuster la politique de crédit.
- Les hypothèses de probabilité de défaut et de perte en cas de défaut sont visibles et modifiables.

**US-6 (exploitation).** En tant que responsable de l'exploitation, je veux une prévision à 28 jours avec un
intervalle, afin de planifier les effectifs.
- La prévision est comparée à une référence naïve avec des métriques publiées.

**US-7 (vie privée).** En tant que responsable de la protection des renseignements personnels, je veux que les
analystes ne voient pas les noms ni les courriels, afin de limiter l'exposition.
- L'export Power BI n'en contient pas ; dans Snowflake, des politiques de masquage s'appliquent.

## 5. Carnet de produit priorisé

Priorité MoSCoW, estimation en points (suite de Fibonacci), sprints de deux semaines.

| # | Élément | Récit | Priorité | Points | Sprint | État |
|---:|---|---|---|---:|---:|---|
| 1 | Données sources synthétiques avec anomalies connues | US-2 | Must | 5 | 1 | Fait |
| 2 | Bronze et silver avec quarantaine | US-2 | Must | 8 | 1 | Fait |
| 3 | Chargement rejouable (MERGE) et réconciliation | US-1 | Must | 5 | 1 | Fait |
| 4 | Historique client de type 2 | US-3 | Must | 8 | 2 | Fait |
| 5 | Gold, taux de change, export | US-4 | Must | 5 | 2 | Fait |
| 6 | Modèle en étoile et tests dbt | US-5 | Must | 8 | 2 | Fait |
| 7 | Indicateurs de flux, risque, cohortes, rentabilité | US-4, US-5 | Should | 8 | 3 | Fait |
| 8 | Prévision avec backtest | US-6 | Should | 5 | 3 | Fait |
| 9 | Excel et export Power BI sans renseignements personnels | US-4, US-7 | Should | 5 | 3 | Fait |
| 10 | Scripts Snowflake (rôles, masquage, chargement) | US-7 | Should | 5 | 4 | Écrit, non exécuté |
| 11 | Déploiement Databricks (bundle) | US-1 | Should | 5 | 4 | Écrit, non déployé |
| 12 | Fichier Power BI et pages de rapport | US-4 | Could | 5 | à planifier | À faire |
| 13 | Alerte sur dérive de la prévision | US-6 | Could | 3 | à planifier | À faire |
| 14 | Ingestion continue (Auto Loader) | US-1 | Won't (cette version) | 8 | | |

**Définition de « terminé ».** Code versionné, tests et analyse statique au vert, documentation à jour,
critères d'acceptation vérifiés.

## 6. Risques

| Risque | Effet | Mesure |
|---|---|---|
| Hypothèses de risque non calibrées | Perte attendue trompeuse | Présentées comme illustratives, centralisées dans `dbt_project.yml` |
| Données synthétiques | Résultats trop favorables au modèle | Réserve écrite dans le carnet et le README |
| Différences entre DuckDB et Snowflake | Erreur au premier déploiement | Différences isolées dans les macros ; premier déploiement à valider |
| Coût infonuagique | Dépassement | Entrepôts à arrêt automatique, moniteur de ressources |
