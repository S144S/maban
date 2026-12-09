"""Identify spouse invitations issued with family-management authorization."""

import sqlalchemy as sa
from alembic import op

revision = "91d267bc45e0"
down_revision = "42a0d938f5be"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "invitations",
        sa.Column("manager_authorized", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema="families",
    )


def downgrade():
    op.drop_column("invitations", "manager_authorized", schema="families")
