"""One-off copy of a database from the SQLite files of the first versions of Patrimônio.

Understands both the last deployed schema (tiers 'Imediato'/'Diferido'/'Alocado', table
`irbracket`, columns `net_imposable_*`/`ir_rate`) and the later one with English names.
The source is opened read-only. Everything is checked before anything is written, and
written in one transaction.
"""

import sqlite3
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy import Connection, Table, func, select, text

from patrimonio_connectors.errors import UnusableDatabaseError
from patrimonio_connectors.sql import tables
from patrimonio_connectors.sql.connector import SqlConnector
from patrimonio_core import models

type Row = dict[str, Any]


class ImportFailedError(UnusableDatabaseError):
    """Nothing was written; the message says why."""


@dataclass(frozen=True)
class _Source:
    table: Table
    model: type[BaseModel]
    names: tuple[str, ...]  # the table's names across SQLite schema versions
    renamed_columns: Mapping[str, str] = field(default_factory=dict[str, str])


# In dependency order: a table comes after the ones it refers to.
_SOURCES = (
    _Source(tables.account, models.Account, ("account",)),
    _Source(tables.account_valuation, models.AccountValuation, ("accountvaluation",)),
    _Source(tables.recurring_rule, models.RecurringRule, ("recurringrule",)),
    _Source(tables.instrument, models.Instrument, ("instrument",)),
    _Source(tables.trade, models.Trade, ("trade",)),
    _Source(tables.price, models.Price, ("price",)),
    _Source(tables.txn, models.Txn, ("txn",)),
    _Source(tables.txn_note, models.TxnNote, ("txnnote",)),
    _Source(tables.recurring_event, models.RecurringEvent, ("recurringevent",)),
    _Source(tables.usd_event, models.UsdEvent, ("usdevent",)),
    _Source(
        tables.person,
        models.Person,
        ("person",),
        {
            "net_imposable_cents": "net_taxable_cents",
            "net_imposable_avg_cents": "net_taxable_avg_cents",
            "ir_rate": "withholding_rate",
        },
    ),
    _Source(tables.tax_bracket, models.TaxBracket, ("irbracket", "taxbracket")),
    _Source(tables.expected_yield, models.ExpectedYield, ("expectedyield",)),
    _Source(tables.setting, models.Setting, ("setting",)),
    _Source(tables.networth_snapshot, models.NetworthSnapshot, ("networthsnapshot",)),
)
_TIERS = {"Imediato": "immediate", "Diferido": "deferred", "Alocado": "allocated"}


@dataclass
class ImportReport:
    copied: dict[str, int]  # table → rows
    warnings: list[str]


def _read_rows(source: _Source, db: sqlite3.Connection) -> list[Row]:
    found: list[list[Row]] = []
    for name in source.names:
        exists = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
        ).fetchone()
        rows = [dict(r) for r in db.execute(f'SELECT * FROM "{name}"')] if exists else []
        if rows:
            found.append(rows)
    if len(found) > 1:
        raise ImportFailedError(f"both {' and '.join(source.names)} hold rows; keep only one")
    return found[0] if found else []


def _convert(source: _Source, raw: Row) -> Row:
    row = {source.renamed_columns.get(name, name): value for name, value in raw.items()}
    if "tier" in row:
        row["tier"] = _TIERS.get(row["tier"], row["tier"])
    unknown = row.keys() - source.model.model_fields.keys()
    if unknown:
        raise ImportFailedError(
            f"{source.table.name}: unknown columns {', '.join(sorted(unknown))}; "
            "the file is from an unsupported version"
        )
    return source.model.model_validate(row).model_dump()


def _describe(error: ValidationError) -> str:
    return "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors())


def _read_all(path: Path) -> dict[str, list[Row]]:
    if not path.is_file():
        raise ImportFailedError(f"{path} does not exist")
    result: dict[str, list[Row]] = {}
    problems: list[str] = []
    db = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        db.row_factory = sqlite3.Row
        if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'recurring_rule'").fetchone():
            raise ImportFailedError(
                f"{path} is already in the current format; point DATABASE_URL at it instead"
            )
        for source in _SOURCES:
            rows = result[source.table.name] = []
            for raw in _read_rows(source, db):
                try:
                    rows.append(_convert(source, raw))
                except ValidationError as exc:
                    problems.append(f"{source.table.name} {raw}: {_describe(exc)}")
    except sqlite3.DatabaseError as exc:
        raise ImportFailedError(f"cannot read {path}: {exc}") from exc
    finally:
        db.close()
    if problems:
        raise ImportFailedError("these rows are not valid:\n" + "\n".join(problems))
    if not any(result.values()):
        raise ImportFailedError(f"{path} holds no Patrimônio data")
    return result


def _resolve_dangling(data: dict[str, list[Row]]) -> list[str]:
    """The first versions did not enforce references, the current schema does. Clear an
    optional reference to a row that is gone; leave out a row that needs its target."""
    warnings: list[str] = []
    for source in _SOURCES:
        rows = data[source.table.name]
        for column in source.table.columns:
            for foreign_key in column.foreign_keys:
                target = foreign_key.column
                known = {r[target.name] for r in data[target.table.name]}
                for row in list(rows):
                    value = row[column.name]
                    if value is None or value in known:
                        continue
                    where = f"{source.table.name}: {column.name}={value} no longer exists"
                    if column.nullable:
                        row[column.name] = None
                        warnings.append(f"{where}; cleared in {row}")
                    else:
                        rows.remove(row)
                        warnings.append(f"{where}; left out {row}")
    return warnings


def _write(table: Table, rows: list[Row], connection: Connection) -> None:
    if not rows:
        return
    if table is tables.txn:  # a transaction may be paired with a later one
        connection.execute(table.insert(), [{**r, "resolved_txn_id": None} for r in rows])
        for row in rows:
            if row["resolved_txn_id"] is not None:
                connection.execute(
                    table.update()
                    .where(table.c.id == row["id"])
                    .values(resolved_txn_id=row["resolved_txn_id"])
                )
    else:
        connection.execute(table.insert(), rows)
    if "id" in table.c and connection.dialect.name == "postgresql":
        # New rows continue after the imported ids. SQLite does that by itself.
        connection.execute(
            text("SELECT setval(pg_get_serial_sequence(:table, 'id'), :last)"),
            {"table": table.name, "last": max(r["id"] for r in rows)},
        )


def import_sqlite(path: Path, connector: SqlConnector) -> ImportReport:
    """Copy every row, keeping ids. The target must have its schema and no data."""
    data = _read_all(path)
    warnings = _resolve_dangling(data)
    with connector.engine.begin() as connection:
        for source in _SOURCES:
            if connection.execute(select(func.count()).select_from(source.table)).scalar_one():
                raise ImportFailedError(
                    f"the target database already has data (table {source.table.name})"
                )
        for source in _SOURCES:
            _write(source.table, data[source.table.name], connection)
    return ImportReport(copied={name: len(rows) for name, rows in data.items()}, warnings=warnings)
