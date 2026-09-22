"""add net_imposable_cents and rename net_before_taxes_avg_cents to person

Revision ID: a7ed7cc4ebaa
Revises: d3f4f5ceb021
Create Date: 2026-09-22 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a7ed7cc4ebaa"
down_revision: str | None = "d3f4f5ceb021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # net_before_taxes_avg_cents was mislabeled: its sole use (annual IR
    # taxable-income estimate) is actually net imposable, not net-before-tax.
    # Rename only — values are kept as-is.
    with op.batch_alter_table("person") as batch_op:
        batch_op.alter_column(
            "net_before_taxes_avg_cents", new_column_name="net_imposable_avg_cents"
        )

    with op.batch_alter_table("person") as batch_op:
        batch_op.add_column(sa.Column("net_imposable_cents", sa.Integer(), nullable=True))

    # Backfill with net_before_taxes_cents as a starting point; edit in the
    # settings page to the real net-imposable figure from the payslip.
    op.execute("UPDATE person SET net_imposable_cents = net_before_taxes_cents")

    with op.batch_alter_table("person") as batch_op:
        batch_op.alter_column("net_imposable_cents", nullable=False)


def downgrade() -> None:
    with op.batch_alter_table("person") as batch_op:
        batch_op.drop_column("net_imposable_cents")

    with op.batch_alter_table("person") as batch_op:
        batch_op.alter_column(
            "net_imposable_avg_cents", new_column_name="net_before_taxes_avg_cents"
        )
