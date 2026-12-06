import json
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.expenses.public import analysis_budgets
from app.expenses.public import analysis_entries as expenses
from app.families.public import is_member
from app.income.public import analysis_entries as income
from app.money_locations.public import analysis_locations
from app.plants.public import analysis_care, analysis_plants
from app.shopping.public import analysis_items, analysis_lists
from app.wallets.public import analysis_balance, analysis_ledger

TEHRAN = ZoneInfo("Asia/Tehran")
ROW_LIMIT = 500
PAYLOAD_LIMIT_BYTES = 192 * 1024


class FamilyNotFound(Exception):
    pass


class SnapshotTooLarge(Exception):
    pass


def family_snapshot(sessions, family_id, user_id, start: date, end: date) -> str:
    since = datetime.combine(start, time.min, TEHRAN)
    until = datetime.combine(end + timedelta(days=1), time.min, TEHRAN)
    limit = ROW_LIMIT + 1
    with sessions.begin() as db:
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        if not is_member(db, family_id, user_id):
            raise FamilyNotFound
        datasets = {
            "income": income(db, family_id, since, until, limit),
            "expenses": expenses(db, family_id, since, until, limit),
            "expense_monthly_budgets_current": analysis_budgets(db, family_id, limit),
            "money_locations": analysis_locations(db, family_id, until, limit),
            "family_prepaid_wallet_ledger": analysis_ledger(db, family_id, since, until, limit),
            "plants": analysis_plants(db, family_id, until, limit),
            "plant_care": analysis_care(db, family_id, since, until, limit),
            "shopping_lists_created": analysis_lists(db, family_id, since, until, limit),
            "shopping_items": analysis_items(db, family_id, since, until, limit),
        }
        wallet_balance = analysis_balance(db, family_id, until)

    if any(len(rows) > ROW_LIMIT for rows in datasets.values()):
        raise SnapshotTooLarge
    total_income = sum(row["amount_toman"] for row in datasets["income"])
    total_expenses = sum(row["amount_toman"] for row in datasets["expenses"])
    payload = {
        "start_inclusive": start.isoformat(),
        "end_inclusive": end.isoformat(),
        "time_zone": TEHRAN.key,
        "income_total_toman": str(total_income),
        "expenses_total_toman": str(total_expenses),
        "net_cashflow_toman": str(total_income - total_expenses),
        "family_prepaid_wallet_balance_at_period_end_toman": str(wallet_balance),
        **{name: [_serialize_record(row) for row in rows] for name, rows in datasets.items()},
    }
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    if len(encoded.encode("utf-8")) > PAYLOAD_LIMIT_BYTES:
        raise SnapshotTooLarge
    return encoded


def _serialize_record(row):
    return {
        key: (
            value.astimezone(TEHRAN).isoformat()
            if isinstance(value, datetime)
            else str(value)
            if isinstance(value, int)
            else value
        )
        for key, value in row.items()
    }
