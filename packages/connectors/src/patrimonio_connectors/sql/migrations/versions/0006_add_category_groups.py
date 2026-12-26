"""add category groups

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-26

"""

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "category_group",
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("group", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("category", name=op.f("pk_category_group")),
    )


def downgrade() -> None:
    op.drop_table("category_group")
