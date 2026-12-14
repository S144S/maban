"""Add revocable public links for contact cards."""

import sqlalchemy as sa
from alembic import op

revision = "118e20de4ca9"
down_revision = "5ca8f09e213d"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("contacts", sa.Column("share_token", sa.Uuid()), schema="skilled_people")
    op.create_unique_constraint("skilled_contact_share_token", "contacts", ["share_token"], schema="skilled_people")


def downgrade():
    op.drop_constraint("skilled_contact_share_token", "contacts", schema="skilled_people", type_="unique")
    op.drop_column("contacts", "share_token", schema="skilled_people")
