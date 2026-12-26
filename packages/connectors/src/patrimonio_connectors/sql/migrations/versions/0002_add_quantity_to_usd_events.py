"""add quantity to usd events

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-25

"""

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | None = None
depends_on: str | None = None

_TABLE_KWARGS = {"sqlite_autoincrement": True}


def upgrade() -> None:
    with op.batch_alter_table("usd_event", table_kwargs=_TABLE_KWARGS) as batch_op:
        batch_op.add_column(sa.Column("qty", sa.Integer(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("usd_event", table_kwargs=_TABLE_KWARGS) as batch_op:
        batch_op.drop_column("qty")
