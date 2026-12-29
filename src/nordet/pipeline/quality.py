"""Data quality rules, one list per entity.

A rule is ``(code, condition that is true when the record is bad)``. The first failing rule becomes
the rejection reason shown in the quarantine table; all failing codes are kept too.
"""

from __future__ import annotations

from datetime import timedelta

from pyspark.sql import Column
from pyspark.sql import functions as F

from nordet.config import Batch

MAX_LATENESS_DAYS = 90
CURRENCIES = ["CAD", "USD", "EUR"]
ACCOUNT_TYPES = ["cheques", "epargne", "carte_credit"]
LOAN_PRODUCTS = ["hypotheque", "auto", "personnel"]
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$"

Rule = tuple[str, Column]


def missing(column: str) -> Column:
    return F.col(column).isNull() | (F.trim(F.col(column)) == "")


def unparsable(column: str, typed: str) -> Column:
    """The source had a value but it could not be converted to the target type."""
    return ~missing(column) & F.col(typed).isNull()


def clients_rules(batch: Batch) -> list[Rule]:
    return [
        ("client_id_missing", missing("client_id")),
        ("last_name_missing", missing("last_name")),
        ("email_invalid", ~F.coalesce(F.col("email").rlike(EMAIL_PATTERN), F.lit(False))),
        ("updated_at_invalid", F.col("t_updated_at").isNull()),
        ("risk_rating_invalid", ~F.coalesce(F.col("risk_rating").isin(*"ABCDE"), F.lit(False))),
    ]


def accounts_rules(batch: Batch) -> list[Rule]:
    return [
        ("account_id_missing", missing("account_id")),
        ("account_type_invalid", ~F.coalesce(F.col("account_type").isin(ACCOUNT_TYPES), F.lit(False))),
        ("currency_unsupported", ~F.coalesce(F.col("currency").isin(CURRENCIES), F.lit(False))),
        ("opened_date_invalid", F.col("t_opened_date").isNull()),
        ("client_unknown", F.col("ref_found").isNull()),
    ]


def loans_rules(batch: Batch) -> list[Rule]:
    return [
        ("loan_id_missing", missing("loan_id")),
        ("product_invalid", ~F.coalesce(F.col("product").isin(LOAN_PRODUCTS), F.lit(False))),
        ("principal_invalid", ~F.coalesce(F.col("t_principal") > 0, F.lit(False))),
        ("rate_invalid", ~F.coalesce(F.col("t_annual_rate").between(0, 1), F.lit(False))),
        ("client_unknown", F.col("ref_found").isNull()),
    ]


def loan_snapshots_rules(batch: Batch) -> list[Rule]:
    return [
        ("loan_id_missing", missing("loan_id")),
        ("snapshot_month_invalid", F.col("t_snapshot_month").isNull()),
        ("balance_invalid", F.col("t_balance").isNull()),
        ("balance_negative", F.col("t_balance") < 0),
        ("loan_unknown", F.col("ref_found").isNull()),
    ]


def transactions_rules(batch: Batch) -> list[Rule]:
    after_period = F.lit(batch.end + timedelta(days=1)).cast("timestamp")
    oldest_accepted = F.lit(batch.start - timedelta(days=MAX_LATENESS_DAYS)).cast("timestamp")
    return [
        ("transaction_id_missing", missing("transaction_id")),
        ("account_id_missing", missing("account_id")),
        ("amount_missing", missing("amount")),
        ("amount_invalid", unparsable("amount", "t_amount") | (F.col("t_amount") == 0)),
        ("posted_at_invalid", F.col("t_posted_at").isNull()),
        ("posted_at_future", F.col("t_posted_at") >= after_period),
        ("too_late", F.col("t_posted_at") < oldest_accepted),
        ("currency_unsupported", ~F.coalesce(F.col("currency").isin(CURRENCIES), F.lit(False))),
        ("account_unknown", F.col("ref_found").isNull()),
    ]
