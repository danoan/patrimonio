"""add payslips

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-26

"""

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "payslip",
        sa.Column("person_id", sa.Integer(), nullable=False),
        sa.Column("period", sa.Text(), nullable=False),
        sa.Column("gross_cents", sa.BigInteger(), nullable=False),
        sa.Column("net_before_taxes_cents", sa.BigInteger(), nullable=False),
        sa.Column("net_taxable_cents", sa.BigInteger(), nullable=False),
        sa.Column("withholding_rate", sa.Double(), nullable=False),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["person_id"], ["person.id"], name=op.f("fk_payslip_person_id")),
        sa.PrimaryKeyConstraint("person_id", "period", name=op.f("pk_payslip")),
    )


def downgrade() -> None:
    op.drop_table("payslip")
