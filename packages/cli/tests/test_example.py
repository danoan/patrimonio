from datetime import date, timedelta
from pathlib import Path

import pytest
from typer.testing import CliRunner

from patrimonio_cli import database
from patrimonio_cli.example import MONTHS, fill_with_example
from patrimonio_cli.main import app
from patrimonio_core.memory import InMemoryStorage
from patrimonio_core.services import (
    accounts,
    balances,
    division,
    ledger,
    networth,
    recurring,
    stocks,
    usd,
)
from patrimonio_core.storage import Storage

pytestmark = pytest.mark.integration


@pytest.fixture(name="example", scope="module")
def example_fixture() -> InMemoryStorage:
    storage = InMemoryStorage()
    fill_with_example(storage)
    return storage


def test_the_example_covers_two_years_until_today(example: InMemoryStorage) -> None:
    assert len(networth.monthly_history(example)) == MONTHS
    dates = [txn.date for txn in example.txns.all()]
    assert len({day[:7] for day in dates}) >= MONTHS - 1  # nothing yet, early in the month
    assert max(dates) <= date.today().isoformat()


def test_no_account_of_the_example_is_ever_overdrawn(example: InMemoryStorage) -> None:
    for account in accounts.list_accounts(example):
        rows = ledger.account_statement(account.id, example)
        assert min(row.running_balance for row in rows) >= 0, account.code


def test_every_page_has_something_to_show(example: InMemoryStorage) -> None:
    active, finished = recurring.rules_by_status(example)
    assert active and finished
    last_month = date.today().replace(day=1) - timedelta(days=1)
    split = division.compute_split(example, last_month.replace(day=1), last_month)
    assert len(split.people) == 2
    assert split.total_fixed_cents > 0
    assert ledger.list_pending_txns(example)
    assert stocks.eur_totals(example).tickers_without_price == []
    assert {event.kind for event in usd.list_events(example)} == {"vesting", "sale"}
    assert all(total > 0 for total in balances.tier_totals(example).values())


def test_the_value_of_the_pea_is_that_of_its_shares_and_cash(example: InMemoryStorage) -> None:
    pea = accounts.get_account("PEA", example)
    assert pea is not None
    bought = sum(stocks.net_cents(t) for t in example.trades.all() if t.kind == "buy")
    sold = sum(stocks.net_cents(t) for t in example.trades.all() if t.kind == "sell")
    cash = balances.ledger_balance(pea.id, example) - bought + sold
    assert 0 <= cash < balances.balance(pea.id, example)


def test_the_command_creates_a_new_file_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/mine.db")
    file = tmp_path / "example.db"
    created = CliRunner().invoke(app, ["db", "example", str(file)])
    assert created.exit_code == 0, created.output
    assert [path.name for path in tmp_path.iterdir()] == ["example.db"]

    before = file.read_bytes()
    again = CliRunner().invoke(app, ["db", "example", str(file)])
    assert again.exit_code == 1
    assert "already exists" in again.output
    assert file.read_bytes() == before

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{file}")
    assert "Livret A" in CliRunner().invoke(app, ["accounts", "list"]).output


def test_a_failure_leaves_no_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(_: Storage) -> None:
        raise RuntimeError

    monkeypatch.setattr(database, "fill_with_example", fail)
    result = CliRunner().invoke(app, ["db", "example", str(tmp_path / "example.db")])
    assert result.exit_code == 1
    assert list(tmp_path.iterdir()) == []
