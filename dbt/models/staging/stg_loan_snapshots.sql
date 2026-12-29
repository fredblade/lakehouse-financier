select
    loan_id,
    cast(snapshot_month as date) as snapshot_month,
    balance,
    days_past_due
from {{ source('raw', 'loan_snapshots') }}
