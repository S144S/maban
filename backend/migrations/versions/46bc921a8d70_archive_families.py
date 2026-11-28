"""Archive families while retaining their shared records."""

import sqlalchemy as sa
from alembic import op

revision = "46bc921a8d70"
down_revision = "f2c710a9e631"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("families", sa.Column("archived_at", sa.DateTime(timezone=True)), schema="families")
    op.drop_constraint("families_owner_id_key", "families", schema="families", type_="unique")
    op.create_index(
        "uq_families_active_owner", "families", ["owner_id"], unique=True,
        schema="families", postgresql_where=sa.text("archived_at IS NULL"),
    )


def downgrade():
    if op.get_bind().scalar(sa.text(
        "SELECT EXISTS (SELECT 1 FROM families.families WHERE archived_at IS NOT NULL)"
    )):
        raise RuntimeError("Resolve archived families before rolling back to a version without archiving.")
    op.drop_index("uq_families_active_owner", table_name="families", schema="families")
    op.create_unique_constraint("families_owner_id_key", "families", ["owner_id"], schema="families")
    op.drop_column("families", "archived_at", schema="families")
