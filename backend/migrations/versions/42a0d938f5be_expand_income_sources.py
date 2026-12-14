"""Allow other, borrowing, and loan as income sources."""

import sqlalchemy as sa
from alembic import op

revision = "42a0d938f5be"
down_revision = "8ce04a6db913"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint("income_source", "entries", schema="income", type_="check")
    op.create_check_constraint(
        "income_source",
        "entries",
        "source IN ('salary', 'subsidy', 'voucher', 'gift', 'other', 'borrowing', 'loan')",
        schema="income",
    )


def downgrade():
    # Lock before checking existing entries so concurrent writes cannot slip in before rollback.
    op.drop_constraint("income_source", "entries", schema="income", type_="check")
    entries = sa.table("entries", sa.column("source"), schema="income")
    uses_new_sources = sa.exists().where(entries.c.source.in_(("other", "borrowing", "loan")))
    if op.get_bind().scalar(sa.select(uses_new_sources)):
        raise RuntimeError("Resolve entries with the new income sources before downgrading.")
    op.create_check_constraint(
        "income_source", "entries", "source IN ('salary', 'subsidy', 'voucher', 'gift')", schema="income",
    )
