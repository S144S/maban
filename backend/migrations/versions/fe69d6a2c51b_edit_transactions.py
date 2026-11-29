"""Track transaction edits and logical deletions."""

import sqlalchemy as sa
from alembic import op

revision = "fe69d6a2c51b"
down_revision = "46bc921a8d70"
branch_labels = None
depends_on = None


def upgrade():
    for schema in ("income", "expenses"):
        op.add_column("entries", sa.Column("version", sa.Integer(), nullable=False, server_default="1"), schema=schema)
        op.add_column("entries", sa.Column("deleted_at", sa.DateTime(timezone=True)), schema=schema)


def downgrade():
    for schema in ("income", "expenses"):
        entries = sa.table("entries", sa.column("deleted_at"), schema=schema)
        if op.get_bind().scalar(sa.select(sa.exists().where(entries.c.deleted_at.is_not(None)))):
            raise RuntimeError("Resolve deleted transactions before rollback to avoid restoring them to reports.")
        op.drop_column("entries", "deleted_at", schema=schema)
        op.drop_column("entries", "version", schema=schema)
