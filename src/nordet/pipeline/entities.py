"""Declarative description of each source entity: fields, types, key and reference."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from nordet.pipeline import quality


@dataclass(frozen=True)
class Entity:
    name: str
    fields: tuple[str, ...]
    key: tuple[str, ...]
    rules: Callable
    typed: dict[str, str] = field(default_factory=dict)  # column -> SQL type
    reference: tuple[str, str] | None = None  # (silver table, key column) that must exist


ENTITY_SPECS: tuple[Entity, ...] = (
    # Order matters: an entity is validated against the ones loaded before it.
    Entity(
        "clients",
        (
            "client_id",
            "first_name",
            "last_name",
            "email",
            "birth_date",
            "city",
            "region",
            "segment",
            "risk_rating",
            "client_since",
            "updated_at",
        ),
        ("client_id", "updated_at"),
        quality.clients_rules,
        {"birth_date": "date", "client_since": "date", "updated_at": "timestamp"},
    ),
    Entity(
        "accounts",
        ("account_id", "client_id", "account_type", "currency", "opened_date"),
        ("account_id",),
        quality.accounts_rules,
        {"opened_date": "date"},
        ("client_events", "client_id"),
    ),
    Entity(
        "loans",
        ("loan_id", "client_id", "product", "principal", "annual_rate", "term_months", "origination_date"),
        ("loan_id",),
        quality.loans_rules,
        {
            "principal": "decimal(14,2)",
            "annual_rate": "decimal(7,4)",
            "term_months": "int",
            "origination_date": "date",
        },
        ("client_events", "client_id"),
    ),
    Entity(
        "loan_snapshots",
        ("loan_id", "snapshot_month", "balance", "days_past_due"),
        ("loan_id", "snapshot_month"),
        quality.loan_snapshots_rules,
        {"snapshot_month": "date", "balance": "decimal(14,2)", "days_past_due": "int"},
        ("loans", "loan_id"),
    ),
    Entity(
        "transactions",
        ("transaction_id", "account_id", "posted_at", "amount", "currency", "category", "channel"),
        ("transaction_id",),
        quality.transactions_rules,
        {"posted_at": "timestamp", "amount": "decimal(18,2)"},
        ("accounts", "account_id"),
    ),
)
