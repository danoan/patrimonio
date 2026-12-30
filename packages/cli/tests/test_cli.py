import sqlite3
from pathlib import Path

import pytest
from typer.testing import CliRunner

from patrimonio_cli.main import app
from patrimonio_core.memory import InMemoryStorage
from patrimonio_core.models import Person
from patrimonio_core.periods import current_period
from patrimonio_core.schemas import RecurringRuleCreate
from patrimonio_core.services import recurring

pytestmark = pytest.mark.integration


@pytest.fixture(name="storage")
def storage_fixture() -> InMemoryStorage:
    return InMemoryStorage()


def _run(storage: InMemoryStorage | None, *args: str, ok: bool = True) -> str:
    result = CliRunner().invoke(app, args, obj=storage)
    assert (result.exit_code == 0) == ok, result.output
    return result.output


def _add_accounts(storage: InMemoryStorage) -> None:
    _run(storage, "accounts", "add", "CC", "Checking", "--tier", "immediate")
    options = ("--tier", "deferred", "--type", "savings", "--opening", "100,50")
    _run(storage, "accounts", "add", "SAV", "Savings", *options, "--date", "2024-01-01")


def test_accounts_and_transactions(storage: InMemoryStorage) -> None:
    _add_accounts(storage)
    added = _run(storage, "transactions", "add", "19,99", "--from", "CC", "--to", "SAV",
                 "--date", "2024-02-01", "--comment", "Saving")  # fmt: skip
    assert "Added transaction 1: " in added

    listing = _run(storage, "accounts", "list").splitlines()
    assert listing[0].split() == ["CODE", "NAME", "TIER", "TYPE", "BALANCE"]
    assert "-19,99" in listing[1]
    assert "120,49" in listing[2]
    assert "120,49" in _run(storage, "accounts", "statement", "SAV")
    assert "120,49" in _run(storage, "networth")
    assert "Saving" in _run(storage, "transactions", "list")
    assert "Saving" in _run(storage, "transactions", "search", "saving")
    projection = _run(storage, "projection", "--months", "3").splitlines()
    assert projection[0].split() == ["MONTH", "CAUTIOUS", "EXPECTED", "OPTIMISTIC"]
    assert len(projection) == 4

    assert CliRunner().invoke(app, ["transactions", "delete", "1"], obj=storage, input="n\n")
    assert len(storage.txns.all()) == 1
    _run(storage, "transactions", "delete", "1", "--yes")
    assert storage.txns.all() == []


def test_recurring_rules(storage: InMemoryStorage) -> None:
    _add_accounts(storage)
    for name in ("Rent", "Gym", "Phone"):
        rule = RecurringRuleCreate(kind="fixed", description=name, from_account=1, amount_cents=100)
        recurring.create_rule(rule, storage)
    assert _run(storage, "recurring", "list").count("pending") == 3
    _run(storage, "recurring", "skip", "1")
    assert "Posted 1 rule(s)" in _run(storage, "recurring", "post", "2")
    assert f"Posted 1 rule(s) for {current_period()}" in _run(storage, "recurring", "post")
    assert "pending" not in _run(storage, "recurring", "list")


def test_split(storage: InMemoryStorage) -> None:
    for name in ("Ana", "Rui"):
        storage.people.save(
            Person(
                name=name,
                gross_cents=1000,
                net_before_taxes_cents=1000,
                net_taxable_cents=1000,
                net_taxable_avg_cents=1000,
                withholding_rate=0,
            )
        )
    output = _run(storage, "split")
    assert output.count("50") == 2
    assert "Fixed costs" in output


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (("transactions", "add", "abc", "--to", "CC"), "is not an amount"),
        (("transactions", "add", "5", "--to", "NOPE"), "account 'NOPE' not found"),
        (("transactions", "add", "5"), "at least one of from_account or to_account"),
        (("transactions", "delete", "9"), "Txn 9 not found"),
        (("accounts", "add", "CC", "Again", "--tier", "immediate"), "already exists"),
        (("recurring", "list", "--period", "x"), "period must be YYYY-MM"),
    ],
)
def test_mistakes_are_explained_and_change_nothing(
    storage: InMemoryStorage, args: tuple[str, ...], message: str
) -> None:
    _add_accounts(storage)
    output = _run(storage, *args, ok=False)
    assert message in output
    assert "Traceback" not in output
    assert storage.txns.all() == []
    assert len(storage.accounts.all()) == 2


def test_a_database_that_cannot_be_reached(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://nobody@127.0.0.1:1/none")
    assert "cannot use the database" in _run(None, "networth", ok=False)


def test_database_commands_on_sqlite(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/new.db")
    assert "Run: patrimonio db upgrade" in _run(None, "networth", ok=False)
    assert "up to date" in _run(None, "db", "upgrade")
    _run(None, "accounts", "add", "CC", "Checking", "--tier", "immediate")
    assert "CC" in _run(None, "accounts", "list")
    assert "does not exist" in _run(None, "db", "import-sqlite", "missing.db", ok=False)


def test_import_from_the_first_versions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    old = sqlite3.connect(tmp_path / "old.db")
    old.executescript(
        "CREATE TABLE recurringrule (id); CREATE TABLE setting (key, value);"
        "INSERT INTO setting VALUES ('pfu', '0.31');"
    )
    old.close()
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/old.db")
    assert "earlier version" in _run(None, "db", "upgrade", ok=False)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/new.db")
    assert "Imported 1 rows." in _run(None, "db", "import-sqlite", str(tmp_path / "old.db"))


def test_an_unsupported_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "mysql://host/db")
    assert "must start with" in _run(None, "networth", ok=False)


def test_changes_are_in_the_history(storage: InMemoryStorage) -> None:
    _add_accounts(storage)
    _run(storage, "accounts", "list")  # changes nothing
    _run(storage, "transactions", "add", "5", "--from", "NOPE", ok=False)
    assert [change.made_by for change in storage.changes.all()] == ["cli", "cli"]
    assert [row.entity for row in storage.changed_rows.all()] == ["accounts", "accounts"]
