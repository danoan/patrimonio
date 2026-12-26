"""baseline

Revision ID: 0001
Revises:
Create Date: 2026-12-25

"""

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "account",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("tier", sa.Text(), nullable=False),
        sa.Column("account_type", sa.Text(), nullable=False),
        sa.Column("currency", sa.Text(), nullable=False),
        sa.Column("opening_cents", sa.BigInteger(), nullable=False),
        sa.Column("opening_date", sa.Text(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_account")),
        sa.UniqueConstraint("code", name=op.f("uq_account_code")),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "instrument",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("ticker", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("currency", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_instrument")),
        sa.UniqueConstraint("ticker", name=op.f("uq_instrument_ticker")),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "networth_snapshot",
        sa.Column("period", sa.Text(), nullable=False),
        sa.Column("tier", sa.Text(), nullable=False),
        sa.Column("total_cents", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("period", "tier", name=op.f("pk_networth_snapshot")),
    )
    op.create_table(
        "person",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("gross_cents", sa.BigInteger(), nullable=False),
        sa.Column("net_before_taxes_cents", sa.BigInteger(), nullable=False),
        sa.Column("net_taxable_cents", sa.BigInteger(), nullable=False),
        sa.Column("net_taxable_avg_cents", sa.BigInteger(), nullable=False),
        sa.Column("withholding_rate", sa.Double(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_person")),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "setting",
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_setting")),
    )
    op.create_table(
        "tax_bracket",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("lower_cents", sa.BigInteger(), nullable=False),
        sa.Column("upper_cents", sa.BigInteger(), nullable=False),
        sa.Column("rate", sa.Double(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tax_bracket")),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "account_valuation",
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("period", sa.Text(), nullable=False),
        sa.Column("balance_cents", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["account_id"], ["account.id"], name=op.f("fk_account_valuation_account_id")
        ),
        sa.PrimaryKeyConstraint("account_id", "period", name=op.f("pk_account_valuation")),
    )
    op.create_table(
        "expected_yield",
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("annual_rate", sa.Double(), nullable=False),
        sa.ForeignKeyConstraint(
            ["account_id"], ["account.id"], name=op.f("fk_expected_yield_account_id")
        ),
        sa.PrimaryKeyConstraint("account_id", name=op.f("pk_expected_yield")),
    )
    op.create_table(
        "price",
        sa.Column("instrument_id", sa.Integer(), nullable=False),
        sa.Column("as_of", sa.Text(), nullable=False),
        sa.Column("price_cents", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["instrument_id"], ["instrument.id"], name=op.f("fk_price_instrument_id")
        ),
        sa.PrimaryKeyConstraint("instrument_id", "as_of", name=op.f("pk_price")),
    )
    op.create_table(
        "recurring_rule",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("from_account", sa.Integer(), nullable=True),
        sa.Column("to_account", sa.Integer(), nullable=True),
        sa.Column("amount_cents", sa.BigInteger(), nullable=False),
        sa.Column("category", sa.Text(), nullable=True),
        sa.Column("day_of_month", sa.Integer(), nullable=False),
        sa.Column("start_period", sa.Text(), nullable=True),
        sa.Column("end_period", sa.Text(), nullable=True),
        sa.Column("installments", sa.Integer(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("tags", sa.Text(), nullable=True),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["from_account"], ["account.id"], name=op.f("fk_recurring_rule_from_account")
        ),
        sa.ForeignKeyConstraint(
            ["to_account"], ["account.id"], name=op.f("fk_recurring_rule_to_account")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recurring_rule")),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "trade",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("instrument_id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("date", sa.Text(), nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        sa.Column("price_cents", sa.BigInteger(), nullable=False),
        sa.Column("order_cost_cents", sa.BigInteger(), nullable=False),
        sa.Column("realized_cents", sa.BigInteger(), nullable=True),
        sa.Column("tax_reserved_cents", sa.BigInteger(), nullable=True),
        sa.Column("is_opening", sa.Boolean(), nullable=False),
        sa.Column("source_year", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["instrument_id"], ["instrument.id"], name=op.f("fk_trade_instrument_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_trade")),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "txn",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("date", sa.Text(), nullable=False),
        sa.Column("from_account", sa.Integer(), nullable=True),
        sa.Column("to_account", sa.Integer(), nullable=True),
        sa.Column("amount_cents", sa.BigInteger(), nullable=False),
        sa.Column("category", sa.Text(), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("tags", sa.Text(), nullable=True),
        sa.Column("recurring_id", sa.Integer(), nullable=True),
        sa.Column("trade_id", sa.Integer(), nullable=True),
        sa.Column("source_year", sa.Integer(), nullable=True),
        sa.Column("needs_resolution", sa.Boolean(), nullable=False),
        sa.Column("resolved_txn_id", sa.Integer(), nullable=True),
        sa.Column("resolution_note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.CheckConstraint("amount_cents > 0", name=op.f("ck_txn_positive_amount")),
        sa.ForeignKeyConstraint(["from_account"], ["account.id"], name=op.f("fk_txn_from_account")),
        sa.ForeignKeyConstraint(
            ["recurring_id"], ["recurring_rule.id"], name=op.f("fk_txn_recurring_id")
        ),
        sa.ForeignKeyConstraint(
            ["resolved_txn_id"], ["txn.id"], name=op.f("fk_txn_resolved_txn_id")
        ),
        sa.ForeignKeyConstraint(["to_account"], ["account.id"], name=op.f("fk_txn_to_account")),
        sa.ForeignKeyConstraint(
            ["trade_id"], ["trade.id"], name=op.f("fk_txn_trade_id"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_txn")),
        sqlite_autoincrement=True,
    )
    op.create_index(op.f("ix_txn_date"), "txn", ["date"], unique=False)
    op.create_index(op.f("ix_txn_from_account"), "txn", ["from_account"], unique=False)
    op.create_index(op.f("ix_txn_to_account"), "txn", ["to_account"], unique=False)
    op.create_table(
        "recurring_event",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("rule_id", sa.Integer(), nullable=False),
        sa.Column("period", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("amount_cents", sa.BigInteger(), nullable=True),
        sa.Column("txn_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["rule_id"], ["recurring_rule.id"], name=op.f("fk_recurring_event_rule_id")
        ),
        sa.ForeignKeyConstraint(["txn_id"], ["txn.id"], name=op.f("fk_recurring_event_txn_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recurring_event")),
        sa.UniqueConstraint("rule_id", "period", name=op.f("uq_recurring_event_rule_id")),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "txn_note",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("txn_id", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["txn_id"], ["txn.id"], name=op.f("fk_txn_note_txn_id")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_txn_note")),
        sqlite_autoincrement=True,
    )
    op.create_index(op.f("ix_txn_note_txn_id"), "txn_note", ["txn_id"], unique=False)
    op.create_table(
        "usd_event",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), nullable=False),
        sa.Column("instrument_id", sa.Integer(), nullable=True),
        sa.Column("date", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("gross_usd_cents", sa.BigInteger(), nullable=False),
        sa.Column("net_usd_cents", sa.BigInteger(), nullable=False),
        sa.Column("fx_eur_per_usd", sa.Double(), nullable=False),
        sa.Column("landed_txn_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["instrument_id"], ["instrument.id"], name=op.f("fk_usd_event_instrument_id")
        ),
        sa.ForeignKeyConstraint(
            ["landed_txn_id"], ["txn.id"], name=op.f("fk_usd_event_landed_txn_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_usd_event")),
        sqlite_autoincrement=True,
    )


def downgrade() -> None:
    op.drop_table("usd_event")
    op.drop_index(op.f("ix_txn_note_txn_id"), table_name="txn_note")
    op.drop_table("txn_note")
    op.drop_table("recurring_event")
    op.drop_index(op.f("ix_txn_to_account"), table_name="txn")
    op.drop_index(op.f("ix_txn_from_account"), table_name="txn")
    op.drop_index(op.f("ix_txn_date"), table_name="txn")
    op.drop_table("txn")
    op.drop_table("trade")
    op.drop_table("recurring_rule")
    op.drop_table("price")
    op.drop_table("expected_yield")
    op.drop_table("account_valuation")
    op.drop_table("tax_bracket")
    op.drop_table("setting")
    op.drop_table("person")
    op.drop_table("networth_snapshot")
    op.drop_table("instrument")
    op.drop_table("account")
