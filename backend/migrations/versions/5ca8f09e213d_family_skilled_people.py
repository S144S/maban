"""Add a contact directory for each family."""

import sqlalchemy as sa
from alembic import op

revision = "5ca8f09e213d"
down_revision = "0f6ab831d957"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE SCHEMA skilled_people")
    op.create_table(
        "contacts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("family_id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("specialty", sa.String(80), nullable=False),
        sa.Column("phone", sa.String(16), nullable=False),
        sa.Column("note", sa.String(500)),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.UniqueConstraint("family_id", "request_id", name="skilled_contact_request"),
        schema="skilled_people",
    )


def downgrade():
    op.execute("LOCK TABLE skilled_people.contacts IN ACCESS EXCLUSIVE MODE")
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT 1 FROM skilled_people.contacts)")):
        raise RuntimeError("Export and clear saved contacts before downgrading.")
    op.drop_table("contacts", schema="skilled_people")
    op.execute("DROP SCHEMA skilled_people")
