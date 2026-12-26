from typing import Any, cast

from pydantic import BaseModel
from sqlalchemy import ColumnElement, Connection, Select, Table, and_, func, or_, select
from sqlalchemy.dialects import postgresql, sqlite

from patrimonio_connectors.sql import tables
from patrimonio_core import models


class SqlRepository[T: BaseModel, K]:
    """Stores one core model in one table whose columns are the model's fields."""

    def __init__(self, connection: Connection, table: Table, model: type[T]) -> None:
        self._connection = connection
        self._model = model
        self._table = table
        self._c = table.c
        self._pk = list(table.primary_key.columns)
        is_sqlite = connection.dialect.name == "sqlite"
        self._insert = sqlite.insert if is_sqlite else postgresql.insert

    def _has_key(self, key: K) -> ColumnElement[bool]:
        values = cast(tuple[Any, ...], key if isinstance(key, tuple) else (key,))
        return and_(*(column == value for column, value in zip(self._pk, values, strict=True)))

    def _fetch(self, statement: Select[Any]) -> list[T]:
        rows = self._connection.execute(statement).mappings()
        return [self._model.model_validate(dict(row)) for row in rows]

    def _where(self, *conditions: ColumnElement[bool]) -> list[T]:
        return self._fetch(select(self._table).where(*conditions).order_by(*self._pk))

    def get(self, key: K, /) -> T | None:
        return next(iter(self._where(self._has_key(key))), None)

    def all(self) -> list[T]:
        return self._where()

    def save(self, entity: T, /) -> T:
        values = entity.model_dump()
        if values.get("id") == 0:
            del values["id"]
        statement = self._insert(self._table).values(values)
        key_columns = {column.name for column in self._pk}
        if key_columns <= values.keys():
            changes = {name: value for name, value in values.items() if name not in key_columns}
            statement = statement.on_conflict_do_update(index_elements=self._pk, set_=changes)
        row = self._connection.execute(statement.returning(self._table)).mappings().one()
        return self._model.model_validate(dict(row))

    def delete(self, key: K, /) -> None:
        self._connection.execute(self._table.delete().where(self._has_key(key)))


class SqlTxnRepository(SqlRepository[models.Txn, int]):
    def _newest_first(self, *conditions: ColumnElement[bool]) -> Select[Any]:
        order = (self._c.date.desc(), self._c.id.desc())
        return select(self._table).where(*conditions).order_by(*order)

    def _within(self, start: str | None, end: str | None) -> list[ColumnElement[bool]]:
        conditions: list[ColumnElement[bool]] = []
        if start is not None:
            conditions.append(self._c.date >= start)
        if end is not None:
            conditions.append(self._c.date <= end)
        return conditions

    def _is_pending(self) -> ColumnElement[bool]:
        return and_(
            self._c.needs_resolution,
            self._c.resolved_txn_id.is_(None),
            func.coalesce(self._c.resolution_note, "") == "",
        )

    def _involves(self, account_id: int) -> ColumnElement[bool]:
        return or_(self._c.from_account == account_id, self._c.to_account == account_id)

    def for_account(self, account_id: int) -> list[models.Txn]:
        statement = select(self._table).where(self._involves(account_id))
        return self._fetch(statement.order_by(self._c.date, self._c.id))

    def for_rule(self, rule_id: int) -> list[models.Txn]:
        return self._where(self._c.recurring_id == rule_id)

    def resolved_by(self, txn_id: int) -> list[models.Txn]:
        return self._where(self._c.resolved_txn_id == txn_id)

    def between(self, start: str, end: str) -> list[models.Txn]:
        return self._where(*self._within(start, end))

    def net_flow(self, account_id: int, start: str | None = None, end: str | None = None) -> int:
        amount = func.sum(self._c.amount_cents)
        inflow = amount.filter(self._c.to_account == account_id)
        outflow = amount.filter(self._c.from_account == account_id)
        statement = select(func.coalesce(inflow, 0) - func.coalesce(outflow, 0)).where(
            *self._within(start, end)
        )
        return int(self._connection.execute(statement).scalar_one())

    def tags(self) -> list[str]:
        statement = select(self._c.tags).where(self._c.tags != "").distinct()
        return sorted(self._connection.execute(statement).scalars())

    def first_date(self) -> str | None:
        return self._connection.execute(select(func.min(self._c.date))).scalar_one()

    def recent(self, limit: int) -> list[models.Txn]:
        return self._fetch(self._newest_first().limit(limit))

    def search(self, query: str, exclude_id: int, limit: int) -> list[models.Txn]:
        matches = self._containing(query, self._c.comment, self._c.category, self._c.date)
        return self._fetch(self._newest_first(matches, self._c.id != exclude_id).limit(limit))

    def pending(self) -> list[models.Txn]:
        return self._fetch(self._newest_first(self._is_pending()))

    def _containing(self, text: str, *columns: ColumnElement[str | None]) -> ColumnElement[bool]:
        return or_(*(column.icontains(text, autoescape=True) for column in columns))

    def categories(self) -> list[str]:
        statement = select(self._c.category).where(self._c.category != "").distinct()
        return sorted(self._connection.execute(statement).scalars())

    def _has_tag(self, tag: str) -> ColumnElement[bool]:
        """Exactly this one, among those separated by commas."""
        tags = func.replace(self._c.tags, "  ", " ")
        tags = "," + func.replace(func.replace(tags, ", ", ","), " ,", ",") + ","
        # Unlike LIKE, it tells upper from lower case in every database.
        return func.replace(tags, f",{tag},", "") != tags

    def _matching(self, chosen: models.TxnFilter) -> list[ColumnElement[bool]]:
        conditions = self._within(chosen.date_from, chosen.date_to)
        if chosen.pending != "include":
            is_pending = self._is_pending()
            conditions.append(is_pending if chosen.pending == "only" else ~is_pending)
        if chosen.text is not None:
            columns = (self._c.comment, self._c.category, self._c.tags)
            note = tables.txn_note.c
            in_notes = select(note.txn_id).where(self._containing(chosen.text, note.text))
            conditions.append(
                or_(self._containing(chosen.text, *columns), self._c.id.in_(in_notes))
            )
        if chosen.tag is not None:
            conditions.append(self._has_tag(chosen.tag))
        if chosen.category is not None:
            conditions.append(self._c.category == chosen.category)
        if chosen.account_id is not None:
            conditions.append(self._involves(chosen.account_id))
        return conditions

    def matching(self, chosen: models.TxnFilter, offset: int, limit: int) -> list[models.Txn]:
        statement = self._newest_first(*self._matching(chosen))
        return self._fetch(statement.offset(offset).limit(limit))

    def count_matching(self, chosen: models.TxnFilter) -> int:
        statement = select(func.count()).select_from(self._table).where(*self._matching(chosen))
        return self._connection.execute(statement).scalar_one()


class SqlTxnNoteRepository(SqlRepository[models.TxnNote, int]):
    def for_txn(self, txn_id: int) -> list[models.TxnNote]:
        return self._where(self._c.txn_id == txn_id)

    def counts(self) -> dict[int, int]:
        statement = select(self._c.txn_id, func.count()).group_by(self._c.txn_id)
        return {row[0]: row[1] for row in self._connection.execute(statement)}


class SqlRecurringEventRepository(SqlRepository[models.RecurringEvent, int]):
    def for_rule(self, rule_id: int) -> list[models.RecurringEvent]:
        return self._where(self._c.rule_id == rule_id)

    def for_period(self, period: str) -> list[models.RecurringEvent]:
        return self._where(self._c.period == period)

    def for_txn(self, txn_id: int) -> list[models.RecurringEvent]:
        return self._where(self._c.txn_id == txn_id)


class SqlTradeRepository(SqlRepository[models.Trade, int]):
    def for_instrument(self, instrument_id: int) -> list[models.Trade]:
        return self._fetch(
            select(self._table)
            .where(self._c.instrument_id == instrument_id)
            .order_by(self._c.date, self._c.id)
        )


class SqlValuationRepository(SqlRepository[models.AccountValuation, tuple[int, str]]):
    def for_account(self, account_id: int) -> list[models.AccountValuation]:
        return self._where(self._c.account_id == account_id)


class SqlPriceRepository(SqlRepository[models.Price, tuple[int, str]]):
    def latest(self, instrument_id: int) -> models.Price | None:
        prices = self._where(self._c.instrument_id == instrument_id)
        return prices[-1] if prices else None


class SqlAgentRepository(SqlRepository[models.Agent, int]):
    def for_token_hash(self, token_hash: str) -> models.Agent | None:
        return next(iter(self._where(self._c.token_hash == token_hash)), None)

    def mark_used(self, agent_id: int, at: str) -> None:
        statement = self._table.update().where(self._c.id == agent_id).values(last_used_at=at)
        self._connection.execute(statement)


class SqlChangeRepository(SqlRepository[models.Change, int]):
    def _of(self, made_by: str | None) -> list[ColumnElement[bool]]:
        return [] if made_by is None else [self._c.made_by == made_by]

    def page(self, made_by: str | None, offset: int, limit: int) -> list[models.Change]:
        statement = select(self._table).where(*self._of(made_by)).order_by(self._c.id.desc())
        return self._fetch(statement.offset(offset).limit(limit))

    def count(self, made_by: str | None) -> int:
        statement = select(func.count()).select_from(self._table).where(*self._of(made_by))
        return self._connection.execute(statement).scalar_one()

    def makers(self) -> list[models.Maker]:
        statement = select(self._c.made_by, self._c.agent_name).distinct()
        rows = self._connection.execute(statement).mappings()
        makers = [models.Maker.model_validate(dict(row)) for row in rows]
        return sorted(makers, key=lambda maker: maker.made_by)  # not in the order of the database


class SqlChangedRowRepository(SqlRepository[models.ChangedRow, int]):
    def for_change(self, change_id: int) -> list[models.ChangedRow]:
        return self._where(self._c.change_id == change_id)

    def last_for(self, entity: str, key: str) -> models.ChangedRow | None:
        found = select(self._table).where(self._c.entity == entity, self._c.key == key)
        return next(iter(self._fetch(found.order_by(self._c.id.desc()).limit(1))), None)

    def created_by_agents(self, entity: str) -> dict[str, models.Maker]:
        change = tables.change.c
        statement = (
            select(self._c.key, change.made_by, change.agent_name)
            .join_from(self._table, tables.change)
            .where(
                self._c.entity == entity, self._c.before.is_(None), change.agent_name.is_not(None)
            )
        )
        return {
            row.key: models.Maker(made_by=row.made_by, agent_name=row.agent_name)
            for row in self._connection.execute(statement)
        }


class SqlStorage:
    """A `Storage` over one open connection; whoever opened it owns the transaction."""

    def __init__(self, connection: Connection) -> None:
        self.accounts = SqlRepository[models.Account, int](
            connection, tables.account, models.Account
        )
        self.valuations = SqlValuationRepository(
            connection, tables.account_valuation, models.AccountValuation
        )
        self.txns = SqlTxnRepository(connection, tables.txn, models.Txn)
        self.txn_notes = SqlTxnNoteRepository(connection, tables.txn_note, models.TxnNote)
        self.recurring_rules = SqlRepository[models.RecurringRule, int](
            connection, tables.recurring_rule, models.RecurringRule
        )
        self.recurring_events = SqlRecurringEventRepository(
            connection, tables.recurring_event, models.RecurringEvent
        )
        self.instruments = SqlRepository[models.Instrument, int](
            connection, tables.instrument, models.Instrument
        )
        self.trades = SqlTradeRepository(connection, tables.trade, models.Trade)
        self.prices = SqlPriceRepository(connection, tables.price, models.Price)
        self.usd_events = SqlRepository[models.UsdEvent, int](
            connection, tables.usd_event, models.UsdEvent
        )
        self.people = SqlRepository[models.Person, int](connection, tables.person, models.Person)
        self.payslips = SqlRepository[models.Payslip, tuple[int, str]](
            connection, tables.payslip, models.Payslip
        )
        self.agents = SqlAgentRepository(connection, tables.agent, models.Agent)
        self.tax_brackets = SqlRepository[models.TaxBracket, int](
            connection, tables.tax_bracket, models.TaxBracket
        )
        self.expected_yields = SqlRepository[models.ExpectedYield, int](
            connection, tables.expected_yield, models.ExpectedYield
        )
        self.settings = SqlRepository[models.Setting, str](
            connection, tables.setting, models.Setting
        )
        self.category_groups = SqlRepository[models.CategoryGroup, str](
            connection, tables.category_group, models.CategoryGroup
        )
        self.networth_snapshots = SqlRepository[models.NetworthSnapshot, tuple[str, str]](
            connection, tables.networth_snapshot, models.NetworthSnapshot
        )
        self.changes = SqlChangeRepository(connection, tables.change, models.Change)
        self.changed_rows = SqlChangedRowRepository(
            connection, tables.changed_row, models.ChangedRow
        )
