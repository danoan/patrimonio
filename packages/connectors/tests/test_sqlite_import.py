import sqlite3
from pathlib import Path

import pytest

from patrimonio_connectors.sql.connector import SqlConnector
from patrimonio_connectors.sqlite import SqliteConnector
from patrimonio_connectors.sqlite_import import ImportFailedError, import_sqlite
from patrimonio_core.models import Account, Person

pytestmark = pytest.mark.integration

_COMMON = """
CREATE TABLE account (id INTEGER PRIMARY KEY, code, name, tier, account_type, currency,
    opening_cents, opening_date, active, sort_order);
CREATE TABLE txn (id INTEGER PRIMARY KEY, date, from_account, to_account, amount_cents, category,
    comment, tags, recurring_id, trade_id, source_year, needs_resolution, resolved_txn_id,
    resolution_note, created_at);
CREATE TABLE txnnote (id INTEGER PRIMARY KEY, txn_id, text, created_at);
CREATE TABLE networthsnapshot (period, tier, total_cents);
CREATE TABLE alembic_version (version_num);
INSERT INTO txn VALUES
    (4, '2024-01-05', NULL, 7, 1234, 'c', 'olá', 'a,b', NULL, NULL, 2024, 1, 9, NULL, 'now'),
    (9, '2024-01-06', 7, NULL, 50, NULL, NULL, NULL, 77, NULL, NULL, 0, NULL, NULL, 'now');
INSERT INTO txnnote VALUES (1, 4, 'kept', 'now'), (2, 404, 'orphan', 'now');
"""
_DEPLOYED = (
    _COMMON
    + """
CREATE TABLE person (id INTEGER PRIMARY KEY, name, gross_cents, net_before_taxes_cents,
    net_imposable_cents, net_imposable_avg_cents, ir_rate);
CREATE TABLE irbracket (id INTEGER PRIMARY KEY, lower_cents, upper_cents, rate);
CREATE TABLE taxbracket (id INTEGER PRIMARY KEY, lower_cents, upper_cents, rate);
INSERT INTO account VALUES (7, 'A', 'Acc', 'Diferido', 'savings', 'EUR', 10, '2024-01-01', 0, 3);
INSERT INTO networthsnapshot VALUES ('2024-01', 'Alocado', 5);
INSERT INTO person VALUES (1, 'Ana', 500, 400, 410, 420, 0.124);
INSERT INTO irbracket VALUES (1, 0, 100, 0.11);
"""
)
_RENAMED = (
    _COMMON
    + """
CREATE TABLE person (id INTEGER PRIMARY KEY, name, gross_cents, net_before_taxes_cents,
    net_taxable_cents, net_taxable_avg_cents, withholding_rate);
CREATE TABLE taxbracket (id INTEGER PRIMARY KEY, lower_cents, upper_cents, rate);
INSERT INTO account VALUES (7, 'A', 'Acc', 'deferred', 'savings', 'EUR', 10, '2024-01-01', 0, 3);
INSERT INTO networthsnapshot VALUES ('2024-01', 'allocated', 5);
INSERT INTO person VALUES (1, 'Ana', 500, 400, 410, 420, 0.124);
INSERT INTO taxbracket VALUES (1, 0, 100, 0.11);
"""
)


def _sqlite_file(path: Path, script: str) -> Path:
    db = sqlite3.connect(path)
    db.executescript(script)
    db.close()
    return path


@pytest.mark.parametrize("script", [_DEPLOYED, _RENAMED], ids=["deployed", "renamed"])
def test_import_copies_rows_from_either_schema(
    script: str, tmp_path: Path, database: SqlConnector
) -> None:
    source = _sqlite_file(tmp_path / "old.db", script)
    before = source.read_bytes()

    report = import_sqlite(source, database)

    assert source.read_bytes() == before
    assert {name: n for name, n in report.copied.items() if n} == {
        "account": 1,
        "txn": 2,
        "txn_note": 1,
        "person": 1,
        "tax_bracket": 1,
        "networth_snapshot": 1,
    }
    # The reference to a deleted rule is cleared; the note of a deleted txn is left out.
    assert len(report.warnings) == 2
    with database.transaction() as s:
        assert s.accounts.get(7) == Account(
            id=7,
            code="A",
            name="Acc",
            tier="deferred",
            account_type="savings",
            opening_cents=10,
            opening_date="2024-01-01",
            active=False,
            sort_order=3,
        )
        paired, orphaned = s.txns.get(4), s.txns.get(9)
        assert paired is not None
        assert orphaned is not None
        assert (paired.resolved_txn_id, paired.comment, paired.needs_resolution) == (9, "olá", True)
        assert orphaned.recurring_id is None
        assert s.people.all() == [
            Person(
                id=1,
                name="Ana",
                gross_cents=500,
                net_before_taxes_cents=400,
                net_taxable_cents=410,
                net_taxable_avg_cents=420,
                withholding_rate=0.124,
            )
        ]
        assert s.networth_snapshots.get(("2024-01", "allocated")) is not None
        # New rows continue after the imported ids.
        assert s.txns.save(paired.model_copy(update={"id": 0})).id == 10


def test_import_refuses_a_database_with_data(tmp_path: Path, database: SqlConnector) -> None:
    source = _sqlite_file(tmp_path / "old.db", _RENAMED)
    import_sqlite(source, database)
    with pytest.raises(ImportFailedError, match="already has data"):
        import_sqlite(source, database)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("UPDATE txn SET amount_cents = 0 WHERE id = 4", "greater than 0"),
        ("ALTER TABLE account ADD COLUMN extra", "unknown columns extra"),
        ("INSERT INTO taxbracket VALUES (1, 0, 1, 0)", "both irbracket and taxbracket"),
        ("DELETE FROM irbracket; DELETE FROM account; DELETE FROM person", None),
    ],
)
def test_nothing_is_written_when_the_source_is_unusable(
    change: str, message: str | None, tmp_path: Path, database: SqlConnector
) -> None:
    source = _sqlite_file(tmp_path / "old.db", _DEPLOYED + change + ";")
    if message is None:  # rows whose account is gone still import, unattached
        assert import_sqlite(source, database).copied["txn"] == 2
        return
    with pytest.raises(ImportFailedError, match=message):
        import_sqlite(source, database)
    with database.transaction() as s:
        assert s.accounts.all() == []


def test_unreadable_sources_are_reported(tmp_path: Path, database: SqlConnector) -> None:
    with pytest.raises(ImportFailedError, match="does not exist"):
        import_sqlite(tmp_path / "missing.db", database)
    not_a_database = tmp_path / "text.db"
    not_a_database.write_text("hello " * 100)
    with pytest.raises(ImportFailedError, match="cannot read"):
        import_sqlite(not_a_database, database)
    with pytest.raises(ImportFailedError, match="holds no"):
        import_sqlite(_sqlite_file(tmp_path / "empty.db", "CREATE TABLE x (y);"), database)


def test_a_current_file_is_not_an_old_one(sqlite: SqliteConnector) -> None:
    with pytest.raises(ImportFailedError, match="already in the current format"):
        import_sqlite(Path(sqlite.engine.url.database or ""), sqlite)
