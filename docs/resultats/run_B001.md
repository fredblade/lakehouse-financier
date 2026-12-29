# Rapport de chargement B001

Réconciliation : OK (lus = rejetés + doublons + insérés + mis à jour)

| Entité | Lus | Rejetés | Doublons | Insérés | Mis à jour |
|---|---:|---:|---:|---:|---:|
| clients | 162 | 4 | 1 | 157 | 0 |
| accounts | 64 | 4 | 0 | 60 | 0 |
| loans | 31 | 2 | 0 | 29 | 0 |
| loan_snapshots | 728 | 4 | 1 | 723 | 0 |
| transactions | 20348 | 90 | 92 | 20166 | 0 |

## Motifs de quarantaine

| Entité | Motif | Lignes |
|---|---|---:|
| clients | email_invalid | 2 |
| clients | last_name_missing | 2 |
| accounts | account_type_invalid | 2 |
| accounts | client_unknown | 2 |
| loans | principal_invalid | 2 |
| loan_snapshots | balance_negative | 2 |
| loan_snapshots | loan_unknown | 2 |
| transactions | account_id_missing | 10 |
| transactions | account_unknown | 10 |
| transactions | amount_invalid | 10 |
| transactions | amount_missing | 10 |
| transactions | currency_unsupported | 10 |
| transactions | malformed_record | 10 |
| transactions | posted_at_future | 10 |
| transactions | posted_at_invalid | 10 |
| transactions | too_late | 10 |

Transactions arrivées en retard et acceptées : 157
