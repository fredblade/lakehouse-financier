"""Seeded simulation of a small financial institution (clean data, before quality problems)."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from nordet.config import HISTORY_END, HISTORY_START
from nordet.generator import reference as ref


@dataclass
class World:
    clients: list[dict] = field(default_factory=list)  # one row per version (change feed)
    accounts: list[dict] = field(default_factory=list)
    transactions: list[dict] = field(default_factory=list)
    loans: list[dict] = field(default_factory=list)
    loan_snapshots: list[dict] = field(default_factory=list)


def _weighted(rng: random.Random, pairs):
    values, weights = zip(*pairs, strict=True)
    return rng.choices(values, weights)[0]


def _day_range(start: date, end: date):
    for offset in range((end - start).days + 1):
        yield start + timedelta(days=offset)


def _timestamp(rng: random.Random, day: date) -> str:
    moment = datetime.combine(day, time(rng.randint(6, 22), rng.randint(0, 59), rng.randint(0, 59)))
    return moment.isoformat()


def _city(rng: random.Random) -> tuple[str, str]:
    city, region, _ = rng.choices(ref.CITIES, [c[2] for c in ref.CITIES])[0]
    return city, region


def _make_clients(rng: random.Random, count: int) -> tuple[list[dict], dict[str, dict]]:
    """Return the client change feed and, for the simulation, one profile per client."""
    versions: list[dict] = []
    profiles: dict[str, dict] = {}
    span = (HISTORY_END - HISTORY_START).days
    for number in range(1, count + 1):
        client_id = f"CL-{number:05d}"
        # 60 % of clients already existed when the history starts; the others join over time.
        joined = HISTORY_START if rng.random() < 0.6 else HISTORY_START + timedelta(rng.randint(1, span - 20))
        churned = joined + timedelta(rng.randint(60, 900)) if rng.random() < 0.18 else None
        first, last = rng.choice(ref.FIRST_NAMES), rng.choice(ref.LAST_NAMES)
        city, region = _city(rng)
        row = {
            "client_id": client_id,
            "first_name": first,
            "last_name": last,
            "email": f"client{number:05d}@exemple.ca",
            "birth_date": date(rng.randint(1945, 2005), rng.randint(1, 12), rng.randint(1, 28)).isoformat(),
            "city": city,
            "region": region,
            "segment": _weighted(rng, ref.SEGMENTS),
            "risk_rating": _weighted(rng, ref.RISK_RATINGS),
            "client_since": joined.isoformat(),
            "updated_at": datetime.combine(joined, time(8)).isoformat(),
        }
        versions.append(row)
        profiles[client_id] = {
            "joined": joined,
            "churned": churned,
            "segment": row["segment"],
            "risk_rating": row["risk_rating"],
            "activity": rng.lognormvariate(0, 0.5),
        }
        # Slowly changing attributes: moves, segment changes, risk re-ratings.
        current = row
        change_day = joined + timedelta(rng.randint(90, 800))
        while change_day <= HISTORY_END:
            current = dict(current, updated_at=datetime.combine(change_day, time(9, 30)).isoformat())
            kind = rng.choice(("city", "risk_rating", "segment"))
            if kind == "city":
                current["city"], current["region"] = _city(rng)
            elif kind == "segment":
                current["segment"] = _weighted(rng, ref.SEGMENTS)
            else:
                current["risk_rating"] = _weighted(rng, ref.RISK_RATINGS)
            versions.append(current)
            change_day += timedelta(rng.randint(150, 900))
    return versions, profiles


def _make_accounts(rng: random.Random, profiles: dict[str, dict]) -> list[dict]:
    accounts: list[dict] = []
    for client_id, profile in profiles.items():
        types = ["cheques"]
        if rng.random() < 0.55:
            types.append("carte_credit")
        if rng.random() < 0.25:
            types.append("epargne")
        for account_type in types:
            currency = "CAD"
            if account_type == "epargne" and rng.random() < 0.2:
                currency = rng.choice(("USD", "EUR"))
            accounts.append(
                {
                    "account_id": f"AC-{len(accounts) + 1:06d}",
                    "client_id": client_id,
                    "account_type": account_type,
                    "currency": currency,
                    "opened_date": profile["joined"].isoformat(),
                }
            )
    return accounts


def _day_intensity(day: date) -> float:
    """Calendar effects the forecasting models are expected to discover."""
    weekly = (0.92, 0.90, 0.96, 1.02, 1.22, 1.18, 0.80)[day.weekday()]
    annual = 1.0 + 0.10 * math.sin(2 * math.pi * (day.timetuple().tm_yday - 110) / 365.25)
    if day.month == 12 and 10 <= day.day <= 23:
        annual *= 1.25
    holiday = 0.55 if day.isoformat() in ref.HOLIDAYS else 1.0
    return weekly * annual * holiday


def _is_payday(day: date) -> bool:
    return day.day == 15 or (day + timedelta(1)).day == 1


def _schedule(rng: random.Random) -> dict:
    """Recurring dates of one account. Pay cycles differ, so salaries do not all land the same day."""
    semi_monthly = rng.random() < 0.2
    return {
        # None: paid on the 15th and the last day; otherwise every other Wednesday, Thursday or Friday.
        "pay_cycle": None if semi_monthly else (rng.choice((2, 3, 4)), rng.randint(0, 1)),
        "housing_day": rng.randint(1, 28),
        "savings_day": rng.randint(1, 28),
    }


def _is_pay_date(day: date, cycle: tuple[int, int] | None) -> bool:
    if cycle is None:
        return _is_payday(day)
    weekday, parity = cycle
    return day.weekday() == weekday and (day.toordinal() // 7) % 2 == parity


def _make_transactions(
    rng: random.Random, accounts: list[dict], profiles: dict[str, dict], per_account_day: float
) -> list[dict]:
    categories = [name for name, spec in ref.CATEGORIES.items() if spec[0] > 0]
    weights = [ref.CATEGORIES[name][0] for name in categories]
    transactions: list[dict] = []

    def emit(day: date, account: dict, category: str, amount_scale: float = 1.0) -> None:
        _, mean, sign, channels = ref.CATEGORIES[category]
        amount = round(sign * amount_scale * mean * rng.lognormvariate(-0.18, 0.6), 2)
        transactions.append(
            {
                "transaction_id": f"TX-{len(transactions) + 1:08d}",
                "account_id": account["account_id"],
                "posted_at": _timestamp(rng, day),
                "amount": amount,
                "currency": account["currency"],
                "category": category,
                "channel": rng.choice(channels),
            }
        )

    schedules = {a["account_id"]: _schedule(rng) for a in accounts if a["account_type"] == "cheques"}

    for day in _day_range(HISTORY_START, HISTORY_END):
        intensity = _day_intensity(day)
        payday = _is_payday(day)
        for account in accounts:
            profile = profiles[account["client_id"]]
            if day < profile["joined"] or (profile["churned"] and day > profile["churned"]):
                continue
            if account["account_type"] == "cheques":
                schedule = schedules[account["account_id"]]
                scale = {"particulier": 1.0, "professionnel": 1.8, "entreprise": 3.5}[profile["segment"]]
                if _is_pay_date(day, schedule["pay_cycle"]):
                    emit(day, account, "salaire", scale)
                if day.day == schedule["housing_day"]:
                    emit(day, account, "logement", scale)
                if day.day == schedule["savings_day"]:
                    emit(day, account, "virement_sortant", 3.5 * scale)
            rate = per_account_day * profile["activity"] * intensity * (1.35 if payday else 1.0)
            if account["account_type"] == "epargne":
                rate *= 0.08
            if rng.random() < rate:
                category = rng.choices(categories, weights)[0]
                if account["account_type"] == "epargne":
                    category = rng.choice(("virement_entrant", "virement_sortant"))
                emit(day, account, category)
    return transactions


def _add_months(day: date, months: int) -> date:
    index = day.year * 12 + day.month - 1 + months
    return date(index // 12, index % 12 + 1, 1)


def _monthly_payment(principal: float, annual_rate: float, term_months: int) -> float:
    r = annual_rate / 12
    return principal * r / (1 - (1 + r) ** -term_months)


def _make_loans(rng: random.Random, profiles: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    products = {
        # product: (weight, min principal, max principal, spread over policy rate, terms)
        "hypotheque": (30, 150_000, 550_000, 0.019, (240, 300)),
        "auto": (35, 12_000, 55_000, 0.036, (48, 60, 72)),
        "personnel": (35, 3_000, 30_000, 0.061, (24, 36, 60)),
    }
    # Monthly probability that a current loan misses a payment, by risk rating.
    miss = {"A": 0.002, "B": 0.005, "C": 0.012, "D": 0.030, "E": 0.065}
    loans: list[dict] = []
    snapshots: list[dict] = []
    for client_id, profile in profiles.items():
        if rng.random() >= 0.36:
            continue
        product = rng.choices(list(products), [p[0] for p in products.values()])[0]
        _, low, high, spread, terms = products[product]
        earliest = max(profile["joined"], date(2022, 1, 1))
        if profile["joined"] == HISTORY_START:
            earliest = date(2022, 1, 1)
        originated = earliest + timedelta(rng.randint(0, max((date(2026, 9, 30) - earliest).days, 1)))
        principal = round(rng.uniform(low, high), -2)
        rate = round(0.03 + spread + rng.uniform(-0.004, 0.004), 4)
        term = rng.choice(terms)
        loan_id = f"LN-{len(loans) + 1:05d}"
        loans.append(
            {
                "loan_id": loan_id,
                "client_id": client_id,
                "product": product,
                "principal": principal,
                "annual_rate": rate,
                "term_months": term,
                "origination_date": originated.isoformat(),
            }
        )
        balance, days_past_due = principal, 0
        payment = _monthly_payment(principal, rate, term)
        month = _add_months(originated, 1)
        while month <= HISTORY_END and balance > 0:
            roll = rng.random()
            if days_past_due == 0:
                days_past_due = 30 if roll < miss[profile["risk_rating"]] else 0
            elif days_past_due < 90:
                days_past_due = 0 if roll < 0.55 else days_past_due + 30 if roll > 0.72 else days_past_due
            else:
                days_past_due = 0 if roll < 0.06 else days_past_due + 30
            if days_past_due == 0:
                balance = max(balance - (payment - balance * rate / 12), 0.0)
            if month >= HISTORY_START:
                snapshots.append(
                    {
                        "loan_id": loan_id,
                        "snapshot_month": month.isoformat(),
                        "balance": round(balance, 2),
                        "days_past_due": days_past_due,
                    }
                )
            month = _add_months(month, 1)
    return loans, snapshots


def build_world(seed: int = 42, n_clients: int = 2500, per_account_day: float = 0.09) -> World:
    rng = random.Random(seed)
    clients, profiles = _make_clients(rng, n_clients)
    accounts = _make_accounts(rng, profiles)
    transactions = _make_transactions(rng, accounts, profiles, per_account_day)
    loans, snapshots = _make_loans(rng, profiles)
    return World(clients, accounts, transactions, loans, snapshots)
