"""Add personal savings as a fixed-value asset."""

import sqlalchemy as sa
from alembic import op

revision = "8ce04a6db913"
down_revision = "fe69d6a2c51b"
branch_labels = None
depends_on = None

LEGACY_FIELDS = (
    "(kind IN ('house', 'land') AND title IS NOT NULL AND length(trim(title)) > 0 AND location IS NOT "
    "NULL AND length(trim(location)) > 0 AND area_sqm IS NOT NULL AND area_sqm > 0 AND area_sqm <= "
    "1000000000 AND brand IS NULL AND model IS NULL AND manufacture_year IS NULL AND year_calendar IS "
    "NULL) "
    "OR (kind = 'car' AND title IS NULL AND location IS NULL AND area_sqm IS NULL AND (brand IS NULL OR "
    "length(trim(brand)) > 0) AND model IS NOT NULL AND length(trim(model)) > 0 AND manufacture_year IS "
    "NOT NULL AND year_calendar IS NOT NULL AND ((year_calendar = 'solar' AND manufacture_year BETWEEN "
    "1200 AND 1500) OR (year_calendar = 'gregorian' AND manufacture_year BETWEEN 1886 AND 2100)))"
)
SAVINGS_FIELDS = (
    "(kind = 'savings' AND title IS NOT NULL AND length(trim(title)) > 0 "
    "AND savings_amount_toman IS NOT NULL AND savings_amount_toman BETWEEN 1 AND 1000000000000 "
    "AND location IS NULL AND area_sqm IS NULL AND brand IS NULL AND model IS NULL "
    "AND manufacture_year IS NULL AND year_calendar IS NULL AND purchase_price_toman IS NULL "
    "AND price_per_sqm_toman IS NULL AND current_unit_price_toman IS NULL AND rate_updated_at IS NULL) "
    "OR (kind <> 'savings' AND savings_amount_toman IS NULL)"
)


def upgrade():
    op.add_column("entries", sa.Column("savings_amount_toman", sa.BigInteger()), schema="assets")
    op.drop_constraint("asset_kind", "entries", schema="assets", type_="check")
    op.drop_constraint("asset_fields", "entries", schema="assets", type_="check")
    op.create_check_constraint("asset_kind", "entries", "kind IN ('house', 'land', 'car', 'savings')", schema="assets")
    op.create_check_constraint("asset_fields", "entries", "kind = 'savings' OR " + LEGACY_FIELDS, schema="assets")
    op.create_check_constraint("asset_savings_fields", "entries", SAVINGS_FIELDS, schema="assets")


def downgrade():
    entries = sa.table("entries", sa.column("kind"), schema="assets")
    if op.get_bind().scalar(sa.select(sa.exists().where(entries.c.kind == "savings"))):
        raise RuntimeError("Preserve savings entries before rolling back.")
    op.drop_constraint("asset_savings_fields", "entries", schema="assets", type_="check")
    op.drop_column("entries", "savings_amount_toman", schema="assets")
    op.drop_constraint("asset_kind", "entries", schema="assets", type_="check")
    op.drop_constraint("asset_fields", "entries", schema="assets", type_="check")
    op.create_check_constraint("asset_kind", "entries", "kind IN ('house', 'land', 'car')", schema="assets")
    op.create_check_constraint("asset_fields", "entries", LEGACY_FIELDS, schema="assets")
