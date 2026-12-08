"""Expense writing contract bound to a caller-owned transaction.

Only composition code supplies the session; callers receive an opaque expense ID.
"""

from uuid import UUID, uuid5

from sqlalchemy import func, select

from app.expenses.models import ExpenseCategory, ExpenseEntry
from app.expenses.schemas import CreateExpense
from app.expenses.service import Expense


class PurchaseExpenses:
    def __init__(self, session, access):
        self._service = Expense(session, access)

    def record(self, *, family_id, user_id, item_id, name, quantity, note, amount_toman, category_id) -> UUID:
        service = self._service
        service.access.authorize(family_id, user_id)
        if category_id is None:
            service.lock_categories(family_id)
            category_id = service.ensure_default(family_id, user_id).id
        result = service.create(family_id, user_id, CreateExpense(
            amount_toman=amount_toman, category_id=category_id, paid_by_member_id=user_id,
            title=name[:80], description=" · ".join(value for value in (name, quantity, note) if value)[:500],
            request_id=uuid5(item_id, "shopping-expense"),
        ))
        return UUID(result["id"])


def analysis_entries(db, family_id, start, end, limit):
    row = ExpenseEntry
    occurred_at = func.coalesce(row.occurred_at, row.created_at)
    return db.execute(select(
        occurred_at.label("occurred_at"), row.amount_toman, row.title, row.description,
        func.coalesce(row.category_name, row.category).label("category"),
    ).where(
        row.family_id == family_id, row.deleted_at.is_(None), occurred_at >= start, occurred_at < end,
    ).order_by(occurred_at, row.id).limit(limit)).mappings().all()


def analysis_budgets(db, family_id, limit):
    row = ExpenseCategory
    return db.execute(select(row.name, row.monthly_limit_toman).where(
        row.family_id == family_id, row.monthly_limit_toman.is_not(None),
    ).order_by(row.name).limit(limit)).mappings().all()
