"""Assign historical portfolios to each registrant's first family."""

import sqlalchemy as sa
from alembic import op

revision = "0f6ab831d957"
down_revision = "91d267bc45e0"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TEMP TABLE portfolio_destinations ON COMMIT DROP AS
        SELECT DISTINCT ON (m.user_id) m.user_id, m.family_id
        FROM families.memberships m
        ORDER BY m.user_id, m.joined_at, m.id
    """)
    for schema in ("assets", "investments"):
        for table in ("entries", "valuation_history"):
            op.add_column(table, sa.Column("family_id", sa.Uuid()), schema=schema)
            op.create_index(f"ix_{schema}_{table}_family_id", table, ["family_id"], schema=schema)
        op.alter_column("valuation_history", "user_id", nullable=True, schema=schema)
        op.create_check_constraint(
            "valuation_scope", "valuation_history", "(user_id IS NULL) <> (family_id IS NULL)", schema=schema,
        )
        op.execute(f"""
            UPDATE {schema}.entries e SET family_id = d.family_id
            FROM portfolio_destinations d WHERE e.user_id = d.user_id AND d.family_id IS NOT NULL
        """)

    op.alter_column("rates", "user_id", new_column_name="scope_id", schema="investments")
    op.add_column("rates", sa.Column("scope_type", sa.String(8), server_default="personal", nullable=False),
                  schema="investments")
    op.alter_column("rates", "scope_type", server_default=None, schema="investments")
    op.drop_constraint("rates_pkey", "rates", schema="investments", type_="primary")
    op.create_primary_key("rates_pkey", "rates", ["scope_type", "scope_id", "kind", "symbol"],
                          schema="investments")
    op.create_check_constraint("rate_scope_type", "rates", "scope_type IN ('personal', 'family')",
                               schema="investments")
    # A family has one rate per instrument. Prefer the most recently recorded rate.
    op.execute("""
        INSERT INTO investments.rates (scope_type, scope_id, kind, symbol, unit_price_toman, updated_at)
        SELECT DISTINCT ON (e.family_id, r.kind, r.symbol)
               'family', e.family_id, r.kind, r.symbol, r.unit_price_toman, r.updated_at
        FROM investments.entries e
        JOIN investments.rates r ON r.scope_type = 'personal' AND r.scope_id = e.user_id
             AND r.kind = e.kind AND r.symbol = COALESCE(e.symbol, '')
        WHERE e.family_id IS NOT NULL
        ORDER BY e.family_id, r.kind, r.symbol, r.updated_at DESC, r.scope_id
    """)
    op.execute("""
        INSERT INTO investments.valuation_history (family_id, recorded_at, holdings)
        SELECT e.family_id, transaction_timestamp(), jsonb_agg(jsonb_build_object(
            'id', e.id::text, 'kind', e.kind, 'label', COALESCE(e.symbol, e.kind),
            'quantity', COALESCE(e.shares::numeric, e.grams, e.quantity)::text,
            'price', r.unit_price_toman::text
        ) ORDER BY e.id)
        FROM investments.entries e LEFT JOIN investments.rates r
            ON r.scope_type = 'family' AND r.scope_id = e.family_id
            AND r.kind = e.kind AND r.symbol = COALESCE(e.symbol, '')
        WHERE e.family_id IS NOT NULL GROUP BY e.family_id
    """)
    op.execute("""
        INSERT INTO assets.valuation_history (family_id, recorded_at, holdings)
        SELECT family_id, transaction_timestamp(), jsonb_agg(jsonb_build_object(
            'id', id::text, 'kind', kind, 'label', CASE WHEN kind = 'car' THEN model ELSE title END,
            'quantity', COALESCE(area_sqm::text, '1'),
            'price', COALESCE(savings_amount_toman, current_unit_price_toman)::text
        ) ORDER BY id)
        FROM assets.entries WHERE family_id IS NOT NULL GROUP BY family_id
    """)


def downgrade():
    for schema in ("assets", "investments"):
        for table in ("entries", "valuation_history"):
            if op.get_bind().scalar(sa.text(f"SELECT EXISTS (SELECT 1 FROM {schema}.{table} WHERE family_id IS NOT NULL)")):
                raise RuntimeError("Export and reconcile shared portfolios before downgrading.")
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT 1 FROM investments.rates WHERE scope_type = 'family')")):
        raise RuntimeError("Export and reconcile shared rates before downgrading.")
    op.drop_constraint("rate_scope_type", "rates", schema="investments", type_="check")
    op.drop_constraint("rates_pkey", "rates", schema="investments", type_="primary")
    op.drop_column("rates", "scope_type", schema="investments")
    op.alter_column("rates", "scope_id", new_column_name="user_id", schema="investments")
    op.create_primary_key("rates_pkey", "rates", ["user_id", "kind", "symbol"], schema="investments")
    for schema in ("assets", "investments"):
        op.drop_constraint("valuation_scope", "valuation_history", schema=schema, type_="check")
        op.alter_column("valuation_history", "user_id", nullable=False, schema=schema)
        for table in ("entries", "valuation_history"):
            op.drop_index(f"ix_{schema}_{table}_family_id", table_name=table, schema=schema)
            op.drop_column(table, "family_id", schema=schema)
