"""Table definitions. Column names match the fields of the core models.

Dates and periods are stored as ISO text, exactly as core handles them; amounts are
BIGINT cents.
"""

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Double,
    ForeignKey,
    Identity,
    Index,
    Integer,
    MetaData,
    Table,
    Text,
    UniqueConstraint,
)

metadata = MetaData(
    naming_convention={
        "pk": "pk_%(table_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ix": "ix_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
    }
)


def _id() -> Column[int]:
    """Tables with one also set `sqlite_autoincrement`: without it, SQLite gives a new row the
    id of the last one if that was deleted. Postgres never reuses ids."""
    return Column("id", Integer, Identity(), primary_key=True)


def _ref(
    name: str, target: str, *, optional: bool = False, ondelete: str | None = None
) -> Column[int]:
    return Column(name, Integer, ForeignKey(target, ondelete=ondelete), nullable=optional)


account = Table(
    "account",
    metadata,
    _id(),
    Column("code", Text, nullable=False),
    Column("name", Text, nullable=False),
    Column("tier", Text, nullable=False),
    Column("account_type", Text, nullable=False),
    Column("currency", Text, nullable=False),
    Column("opening_cents", BigInteger, nullable=False),
    Column("opening_date", Text, nullable=False),
    Column("active", Boolean, nullable=False),
    Column("sort_order", Integer, nullable=False),
    UniqueConstraint("code"),
    sqlite_autoincrement=True,
)

account_valuation = Table(
    "account_valuation",
    metadata,
    Column("account_id", Integer, ForeignKey("account.id"), primary_key=True),
    Column("period", Text, primary_key=True),
    Column("balance_cents", BigInteger, nullable=False),
    Column("created_at", Text, nullable=False),
)

recurring_rule = Table(
    "recurring_rule",
    metadata,
    _id(),
    Column("kind", Text, nullable=False),
    Column("description", Text, nullable=False),
    _ref("from_account", "account.id", optional=True),
    _ref("to_account", "account.id", optional=True),
    Column("amount_cents", BigInteger, nullable=False),
    Column("category", Text),
    Column("day_of_month", Integer, nullable=False),
    Column("start_period", Text),
    Column("end_period", Text),
    Column("installments", Integer),
    Column("active", Boolean, nullable=False),
    Column("notes", Text),
    Column("tags", Text),
    Column("created_at", Text, nullable=False),
    sqlite_autoincrement=True,
)

instrument = Table(
    "instrument",
    metadata,
    _id(),
    Column("ticker", Text, nullable=False),
    Column("name", Text),
    Column("currency", Text, nullable=False),
    UniqueConstraint("ticker"),
    sqlite_autoincrement=True,
)

trade = Table(
    "trade",
    metadata,
    _id(),
    _ref("instrument_id", "instrument.id"),
    Column("kind", Text, nullable=False),
    Column("date", Text, nullable=False),
    Column("qty", Integer, nullable=False),
    Column("price_cents", BigInteger, nullable=False),
    Column("order_cost_cents", BigInteger, nullable=False),
    Column("realized_cents", BigInteger),
    Column("tax_reserved_cents", BigInteger),
    Column("is_opening", Boolean, nullable=False),
    Column("source_year", Integer),
    Column("created_at", Text, nullable=False),
    sqlite_autoincrement=True,
)

price = Table(
    "price",
    metadata,
    Column("instrument_id", Integer, ForeignKey("instrument.id"), primary_key=True),
    Column("as_of", Text, primary_key=True),
    Column("price_cents", BigInteger, nullable=False),
)

txn = Table(
    "txn",
    metadata,
    _id(),
    Column("date", Text, nullable=False, index=True),
    Column("from_account", Integer, ForeignKey("account.id"), index=True),
    Column("to_account", Integer, ForeignKey("account.id"), index=True),
    Column("amount_cents", BigInteger, nullable=False),
    Column("category", Text),
    Column("comment", Text),
    Column("tags", Text),
    _ref("recurring_id", "recurring_rule.id", optional=True),
    _ref("trade_id", "trade.id", optional=True, ondelete="SET NULL"),
    Column("source_year", Integer),
    Column("needs_resolution", Boolean, nullable=False),
    _ref("resolved_txn_id", "txn.id", optional=True),
    Column("resolution_note", Text),
    Column("created_at", Text, nullable=False),
    CheckConstraint("amount_cents > 0", name="positive_amount"),
    sqlite_autoincrement=True,
)

txn_note = Table(
    "txn_note",
    metadata,
    _id(),
    Column("txn_id", Integer, ForeignKey("txn.id"), nullable=False, index=True),
    Column("text", Text, nullable=False),
    Column("created_at", Text, nullable=False),
    sqlite_autoincrement=True,
)

recurring_event = Table(
    "recurring_event",
    metadata,
    _id(),
    Column("rule_id", Integer, ForeignKey("recurring_rule.id"), nullable=False),
    Column("period", Text, nullable=False),
    Column("status", Text, nullable=False),
    Column("amount_cents", BigInteger),
    _ref("txn_id", "txn.id", optional=True),
    Column("created_at", Text, nullable=False),
    UniqueConstraint("rule_id", "period"),
    sqlite_autoincrement=True,
)

usd_event = Table(
    "usd_event",
    metadata,
    _id(),
    _ref("instrument_id", "instrument.id", optional=True),
    Column("date", Text, nullable=False),
    Column("kind", Text, nullable=False),
    Column("qty", Integer),
    Column("gross_usd_cents", BigInteger, nullable=False),
    Column("net_usd_cents", BigInteger, nullable=False),
    Column("fx_eur_per_usd", Double, nullable=False),
    _ref("landed_txn_id", "txn.id", optional=True),
    Column("created_at", Text, nullable=False),
    sqlite_autoincrement=True,
)

person = Table(
    "person",
    metadata,
    _id(),
    Column("name", Text, nullable=False),
    Column("gross_cents", BigInteger, nullable=False),
    Column("net_before_taxes_cents", BigInteger, nullable=False),
    Column("net_taxable_cents", BigInteger, nullable=False),
    Column("net_taxable_avg_cents", BigInteger, nullable=False),
    Column("withholding_rate", Double, nullable=False),
    sqlite_autoincrement=True,
)

payslip = Table(
    "payslip",
    metadata,
    Column("person_id", Integer, ForeignKey("person.id"), primary_key=True),
    Column("period", Text, primary_key=True),
    Column("gross_cents", BigInteger, nullable=False),
    Column("net_before_taxes_cents", BigInteger, nullable=False),
    Column("net_taxable_cents", BigInteger, nullable=False),
    Column("withholding_rate", Double, nullable=False),
    Column("created_at", Text, nullable=False),
)

agent = Table(
    "agent",
    metadata,
    _id(),
    Column("client_id", Text, nullable=False, unique=True),
    Column("name", Text, nullable=False),
    Column("token_hash", Text, nullable=False, unique=True),
    Column("created_at", Text, nullable=False),
    Column("last_used_at", Text),
    sqlite_autoincrement=True,
)

tax_bracket = Table(
    "tax_bracket",
    metadata,
    _id(),
    Column("lower_cents", BigInteger, nullable=False),
    Column("upper_cents", BigInteger, nullable=False),
    Column("rate", Double, nullable=False),
    sqlite_autoincrement=True,
)

expected_yield = Table(
    "expected_yield",
    metadata,
    Column("account_id", Integer, ForeignKey("account.id"), primary_key=True),
    Column("annual_rate", Double, nullable=False),
)

setting = Table(
    "setting",
    metadata,
    Column("key", Text, primary_key=True),
    Column("value", Text, nullable=False),
)

category_group = Table(
    "category_group",
    metadata,
    Column("category", Text, primary_key=True),
    Column("group", Text, nullable=False),
)

networth_snapshot = Table(
    "networth_snapshot",
    metadata,
    Column("period", Text, primary_key=True),
    Column("tier", Text, primary_key=True),
    Column("total_cents", BigInteger, nullable=False),
)

change = Table(
    "change",
    metadata,
    _id(),
    Column("at", Text, nullable=False),
    Column("made_by", Text, nullable=False),
    Column("agent_name", Text),
    _ref("undoes", "change.id", optional=True),
    _ref("undone_by", "change.id", optional=True),
    sqlite_autoincrement=True,
)

changed_row = Table(
    "changed_row",
    metadata,
    _id(),
    Column("change_id", Integer, ForeignKey("change.id"), nullable=False, index=True),
    Column("entity", Text, nullable=False),
    Column("key", Text, nullable=False),
    Column("before", JSON(none_as_null=True)),
    Column("after", JSON(none_as_null=True)),
    Index("ix_changed_row_entity_key", "entity", "key"),
    sqlite_autoincrement=True,
)
