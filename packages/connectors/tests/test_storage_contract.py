"""Every storage must behave the same: each test runs on all of them."""

import pytest

from patrimonio_core import models
from patrimonio_core.memory import InMemoryStorage
from patrimonio_core.models import (
    Account,
    RecurringEvent,
    RecurringRule,
    Trade,
    Txn,
    TxnFilter,
    TxnNote,
)
from patrimonio_core.recording import RECORDED, recording
from patrimonio_core.schemas import RecurringRuleCreate, TxnCreate
from patrimonio_core.services import (
    history,
    income_tax,
    ledger,
    networth,
    recurring,
    stocks,
)
from patrimonio_core.storage import Connector, Storage

pytestmark = pytest.mark.integration


@pytest.fixture(name="connector", params=["memory", "sqlite", "postgres"])
def connector_fixture(request: pytest.FixtureRequest) -> Connector:
    if request.param == "memory":
        return InMemoryStorage()
    return request.getfixturevalue(request.param)


def _account(storage: Storage, code: str = "A") -> Account:
    return storage.accounts.save(
        Account(code=code, name=code, tier="immediate", opening_date="2024-01-01")
    )


def _txn(storage: Storage, date: str, **fields: object) -> Txn:
    return storage.txns.save(Txn.model_validate({"date": date, "amount_cents": 100, **fields}))


def test_every_repository_round_trips(connector: Connector) -> None:
    with connector.transaction() as s:
        account = _account(s)
        txn = _txn(s, "2024-01-01", to_account=account.id, tags="a, b", needs_resolution=True)
        instrument = s.instruments.save(models.Instrument(ticker="T"))
        rule = s.recurring_rules.save(
            RecurringRule(kind="fixed", description="Rent", amount_cents=3_000_000_000)
        )
        event = s.recurring_events.save(
            RecurringEvent(rule_id=rule.id, period="2024-01", status="posted", txn_id=txn.id)
        )
        note = s.txn_notes.save(TxnNote(txn_id=txn.id, text="olá"))
        trade = s.trades.save(
            Trade(instrument_id=instrument.id, kind="buy", date="2024-01-01", qty=1, price_cents=2)
        )
        price = s.prices.save(
            models.Price(instrument_id=instrument.id, as_of="2024-01-01", price_cents=5)
        )
        usd = s.usd_events.save(
            models.UsdEvent(
                date="2024-01-01",
                kind="sale",
                qty=7,
                gross_usd_cents=2,
                net_usd_cents=1,
                fx_eur_per_usd=0.9234567,
            )
        )
        person = s.people.save(
            models.Person(
                name="Ana",
                gross_cents=1,
                net_before_taxes_cents=1,
                net_taxable_cents=1,
                net_taxable_avg_cents=1,
                withholding_rate=0.124,
            )
        )
        payslip = s.payslips.save(
            models.Payslip(
                person_id=person.id,
                period="2024-01",
                gross_cents=3,
                net_before_taxes_cents=1,
                net_taxable_cents=2,
                withholding_rate=0.124,
            )
        )
        agent = s.agents.save(models.Agent(client_id="a-1", name="A", token_hash="h"))
        bracket = s.tax_brackets.save(
            models.TaxBracket(lower_cents=0, upper_cents=99_999_999_999, rate=0.45)
        )
        expected = s.expected_yields.save(
            models.ExpectedYield(account_id=account.id, annual_rate=0.031)
        )
        setting = s.settings.save(models.Setting(key="k", value="v"))
        group = s.category_groups.save(models.CategoryGroup(category="Travel", group="leisure"))
        snapshot = s.networth_snapshots.save(
            models.NetworthSnapshot(period="2024-01", tier="immediate", total_cents=-5)
        )
        valuation = s.valuations.save(
            models.AccountValuation(account_id=account.id, period="2024-01", balance_cents=1)
        )

    with connector.transaction() as s:
        assert s.accounts.all() == [account]
        assert s.txns.get(txn.id) == txn
        assert s.instruments.get(instrument.id) == instrument
        assert s.recurring_rules.get(rule.id) == rule
        assert s.recurring_events.get(event.id) == event
        assert s.txn_notes.get(note.id) == note
        assert s.trades.get(trade.id) == trade
        assert s.prices.get((instrument.id, "2024-01-01")) == price
        assert s.usd_events.get(usd.id) == usd
        assert s.people.get(person.id) == person
        assert s.payslips.get((person.id, "2024-01")) == payslip
        assert s.agents.get(agent.id) == agent
        assert s.tax_brackets.get(bracket.id) == bracket
        assert s.expected_yields.get(account.id) == expected
        assert s.settings.get("k") == setting
        assert s.category_groups.get("Travel") == group
        assert s.networth_snapshots.get(("2024-01", "immediate")) == snapshot
        assert s.valuations.get((account.id, "2024-01")) == valuation


def test_save_assigns_an_id_then_replaces(connector: Connector) -> None:
    with connector.transaction() as s:
        first, second = _account(s, "A"), _account(s, "B")
        assert 0 < first.id < second.id
        s.accounts.save(first.model_copy(update={"name": "Renamed"}))
        assert {a.name for a in s.accounts.all()} == {"Renamed", "B"}


def test_ids_are_never_reused(connector: Connector) -> None:
    """A page still showing a deleted row must not act on a newer one."""
    with connector.transaction() as s:
        deleted = _account(s, "OLD")
        s.accounts.delete(deleted.id)
        assert _account(s, "NEW").id > deleted.id


def test_save_replaces_by_natural_key(connector: Connector) -> None:
    with connector.transaction() as s:
        s.settings.save(models.Setting(key="k", value="old"))
        s.settings.save(models.Setting(key="k", value="new"))
        assert [x.value for x in s.settings.all()] == ["new"]


def test_get_and_delete_of_a_missing_row(connector: Connector) -> None:
    with connector.transaction() as s:
        assert s.accounts.get(1) is None
        s.accounts.delete(1)


def test_returned_entities_are_detached(connector: Connector) -> None:
    with connector.transaction() as s:
        account = _account(s)
        account.name = "changed but not saved"
        stored = s.accounts.get(account.id)
        assert stored is not None
        assert stored.name == "A"


def test_transaction_rolls_back_on_error(connector: Connector) -> None:
    with connector.transaction() as s:
        _account(s, "KEPT")
    with pytest.raises(RuntimeError), connector.transaction() as s:
        _account(s, "LOST")
        raise RuntimeError
    with connector.transaction() as s:
        assert [a.code for a in s.accounts.all()] == ["KEPT"]
        assert _account(s, "NEXT").id > 0


def test_agent_queries(connector: Connector) -> None:
    with connector.transaction() as s:
        a = s.agents.save(models.Agent(client_id="a", name="A", token_hash="ha"))
        b = s.agents.save(models.Agent(client_id="b", name="A", token_hash="hb"))
        assert s.agents.for_token_hash("hb") == b
        assert s.agents.for_token_hash("other") is None
        s.agents.mark_used(a.id, "2026-01-01")
        assert s.agents.get(a.id) == a.model_copy(update={"last_used_at": "2026-01-01"})
        assert s.agents.get(b.id) == b
        s.agents.delete(b.id)
        s.agents.mark_used(b.id, "2026-01-01")  # just revoked: it must not come back
        assert s.agents.get(b.id) is None


def test_txn_filters(connector: Connector) -> None:
    with connector.transaction() as s:
        a, b = _account(s, "A"), _account(s, "B")
        rent = _txn(s, "2024-01-01", from_account=a.id, category="Housing", comment="100% Rent")
        food = _txn(s, "2024-01-02", from_account=b.id, category="Food", tags="home, fixed")
        move = _txn(s, "2024-01-03", from_account=a.id, to_account=b.id, category="")
        _txn(s, "2024-01-04", from_account=a.id, category="Housing", needs_resolution=True)

        def found(**chosen: object) -> list[Txn]:
            txn_filter = TxnFilter.model_validate(chosen)
            txns = s.txns.matching(txn_filter, 0, 9)
            assert s.txns.count_matching(txn_filter) == len(txns)
            return txns

        assert found(account_id=a.id) == [move, rent]
        assert found(account_id=b.id) == [move, food]
        assert found(category="Housing") == [rent]
        assert found(category="Hous") == []
        assert found(text="RENT") == [rent]
        assert found(text="0%") == [rent]
        assert found(text="%") == [rent]
        assert found(text="hous") == [rent]
        assert found(text="fixed") == [food]
        assert found(text="2024") == []
        assert found(text="o", account_id=b.id, date_to="2024-01-02") == [food]
        assert s.txns.categories() == ["Food", "Housing"]

        flagged = s.txns.pending()[0]
        assert found(pending="only") == [flagged]
        assert found(pending="include", category="Housing") == [flagged, rent]

        s.txn_notes.save(TxnNote(txn_id=rent.id, text="Ask the Plumber"))
        s.txn_notes.save(TxnNote(txn_id=rent.id, text="The plumber came"))
        assert found(text="PLUMBER") == [rent]
        assert found(text="plumber", account_id=b.id) == []

        assert found(tag="fixed") == found(tag="home") == [food]
        assert found(tag="fix") == found(tag="Fixed") == found(tag="home, fixed") == []
        odd = _txn(s, "2024-01-05", from_account=a.id, tags="100%, a_b ,big trip")
        assert found(tag="100%") == found(tag="a_b") == found(tag="big trip") == [odd]
        assert found(tag="axb") == found(tag="%") == []


def test_txn_queries(connector: Connector) -> None:
    with connector.transaction() as s:
        assert s.txns.first_date() is None
        a, b = _account(s, "A"), _account(s, "B")
        assert s.txns.net_flow(a.id) == 0
        march = _txn(s, "2024-03-01", to_account=a.id, amount_cents=500, comment="100% Rent")
        january = _txn(s, "2024-01-01", from_account=a.id, to_account=b.id, category="Food")
        flagged = _txn(s, "2024-02-01", to_account=a.id, needs_resolution=True)
        blank_note = _txn(
            s, "2024-02-01", to_account=b.id, needs_resolution=True, resolution_note=""
        )
        noted = _txn(s, "2024-02-02", needs_resolution=True, resolution_note="ok")
        paired = _txn(s, "2024-02-03", needs_resolution=True, resolved_txn_id=march.id)

        assert s.txns.first_date() == "2024-01-01"
        assert s.txns.for_account(a.id) == [january, flagged, march]
        assert s.txns.net_flow(a.id) == 500
        assert s.txns.net_flow(a.id, start="2024-02-01") == 600
        assert s.txns.net_flow(a.id, end="2024-01-31") == -100
        assert s.txns.recent(2) == [march, paired]
        assert s.txns.pending() == [blank_note, flagged]
        assert s.txns.count_matching(TxnFilter()) == 4
        assert s.txns.matching(TxnFilter(), 1, 2) == [paired, noted]
        february = TxnFilter(date_from="2024-02-01", date_to="2024-02-28")
        assert s.txns.matching(february, 0, 9) == [paired, noted]
        assert s.txns.count_matching(february) == 2
        assert {t.id for t in s.txns.between("2024-01-01", "2024-02-01")} == {
            january.id,
            flagged.id,
            blank_note.id,
        }
        assert s.txns.resolved_by(march.id) == [paired]
        assert s.txns.search("rent", 0, 9) == [march]
        assert s.txns.search("FOOD", 0, 9) == [january]
        _txn(s, "2023-01-01", tags="home, fixed")
        _txn(s, "2023-01-01", tags="home, fixed")
        _txn(s, "2023-01-01", tags="")
        assert s.txns.tags() == ["home, fixed"]

        accented = _txn(s, "2023-01-01", comment="Água e Pão")
        assert s.txns.search("água E PÃO", 0, 9) == [accented]
        assert s.txns.search("2024-02", flagged.id, 2) == [paired, noted]
        assert s.txns.search("0%", 0, 9) == [march]
        assert s.txns.search("_", 0, 9) == []


def test_remaining_queries(connector: Connector) -> None:
    with connector.transaction() as s:
        account = _account(s)
        txn = _txn(s, "2024-01-01", to_account=account.id)
        for text in ("one", "two"):
            s.txn_notes.save(TxnNote(txn_id=txn.id, text=text))
        assert s.txn_notes.counts() == {txn.id: 2}
        assert [n.text for n in s.txn_notes.for_txn(txn.id)] == ["one", "two"]

        instrument = s.instruments.save(models.Instrument(ticker="T"))
        assert s.prices.latest(instrument.id) is None
        for as_of, cents in (("2024-02-01", 2), ("2024-01-01", 1)):
            s.prices.save(models.Price(instrument_id=instrument.id, as_of=as_of, price_cents=cents))
        latest = s.prices.latest(instrument.id)
        assert latest is not None
        assert latest.price_cents == 2

        for day in ("2024-02-01", "2024-01-01"):
            s.trades.save(
                Trade(instrument_id=instrument.id, kind="buy", date=day, qty=1, price_cents=1)
            )
        dates = [t.date for t in s.trades.for_instrument(instrument.id)]
        assert dates == ["2024-01-01", "2024-02-01"]

        for period in ("2024-02", "2024-01"):
            s.valuations.save(
                models.AccountValuation(account_id=account.id, period=period, balance_cents=1)
            )
        periods = [v.period for v in s.valuations.for_account(account.id)]
        assert periods == ["2024-01", "2024-02"]


def test_deletes_leave_no_dangling_references(connector: Connector) -> None:
    """Postgres enforces references; the services must detach or remove dependents first."""
    with connector.transaction() as s:
        account = _account(s)
        rules = [
            recurring.create_rule(
                RecurringRuleCreate(
                    kind="fixed", description=name, to_account=account.id, amount_cents=100
                ),
                s,
            )
            for name in ("keep", "drop")
        ]
        kept, dropped = (recurring.post_rule(rule.id, "2024-01", s) for rule in rules)
        assert kept.txn_id is not None
        assert dropped.txn_id is not None
        ledger.add_txn_note(dropped.txn_id, "note", s)
        pair = ledger.create_txn(
            TxnCreate(date="2024-01-02", to_account=account.id, amount_cents=1), s
        )
        ledger.resolve_txn(pair.id, s, resolved_txn_id=dropped.txn_id)
        s.usd_events.save(
            models.UsdEvent(
                date="2024-01-01",
                kind="sale",
                gross_usd_cents=1,
                net_usd_cents=1,
                fx_eur_per_usd=1,
                landed_txn_id=dropped.txn_id,
            )
        )
        instrument = s.instruments.save(models.Instrument(ticker="T"))
        trade = s.trades.save(
            Trade(instrument_id=instrument.id, kind="buy", date="2024-01-01", qty=1, price_cents=1)
        )
        _txn(s, "2024-01-03", to_account=account.id, trade_id=trade.id)

    with connector.transaction() as s:
        recurring.delete_rule(rules[0].id, s)
        recurring.delete_rule(rules[1].id, s, delete_txns=True)
        stocks.delete_trade(trade.id, s)

    with connector.transaction() as s:
        assert s.recurring_rules.all() == []
        assert s.recurring_events.all() == []
        assert s.txn_notes.all() == []
        assert s.txns.get(dropped.txn_id) is None
        assert s.txns.get(kept.txn_id) is not None
        detached = s.txns.get(pair.id)
        assert detached is not None
        assert detached.resolved_txn_id is None
        assert [e.landed_txn_id for e in s.usd_events.all()] == [None]


def test_networth_history_is_cached(connector: Connector) -> None:
    with connector.transaction() as s:
        _txn(s, "2024-01-01", to_account=_account(s).id)
        first = networth.monthly_history(s)
        assert len(s.networth_snapshots.all()) == 3 * (len(first) - 1)
        assert networth.monthly_history(s) == first


def test_history_queries(connector: Connector) -> None:
    with connector.transaction() as s:
        first, second, third = (
            s.changes.save(models.Change(at="2026-01-01", made_by=made_by, agent_name=name))
            for made_by, name in (("web", None), ("claude-1", "Claude"), ("web", None))
        )
        assert s.changes.page(None, 0, 2) == [third, second]
        assert s.changes.page("web", 1, 5) == [first]
        assert (s.changes.count(None), s.changes.count("web"), s.changes.count("cli")) == (3, 2, 0)
        assert s.changes.makers() == [
            models.Maker(made_by="claude-1", agent_name="Claude"),
            models.Maker(made_by="web"),
        ]
        undone = s.changes.save(first.model_copy(update={"undone_by": third.id}))
        assert s.changes.get(first.id) == undone

        state = {"name": "Água", "amount_cents": 3_000_000_000, "rate": 0.1, "tags": None}
        rows = [
            s.changed_rows.save(
                models.ChangedRow(
                    change_id=change.id, entity="txns", key=key, before=before, after=state
                )
            )
            for change, key, before in (
                (first, "1", None),
                (first, "2", None),
                (second, "1", state),
            )
        ]
        assert s.changed_rows.for_change(first.id) == rows[:2]
        assert s.changed_rows.last_for("txns", "1") == rows[2]

        assert s.changed_rows.created_by_agents("txns") == {}  # the agent only changed one
        s.changed_rows.save(
            models.ChangedRow(change_id=second.id, entity="txns", key="3", before=None, after=state)
        )
        claude = models.Maker(made_by="claude-1", agent_name="Claude")
        assert s.changed_rows.created_by_agents("txns") == {"3": claude}
        assert s.changed_rows.created_by_agents("trades") == {}
        assert s.changed_rows.last_for("accounts", "1") is None


def test_undoing_with_references(connector: Connector) -> None:
    """The database checks the references, so the order in which rows come back matters."""
    web = models.Maker(made_by="web")

    def data() -> dict[str, list[str]]:
        with connector.transaction() as s:
            return {name: sorted(map(repr, getattr(s, name).all())) for name in RECORDED}

    def undo_last() -> None:
        with recording(connector, web) as s:
            history.undo(s.changes.page(None, 0, 1)[0].id, s)

    with connector.transaction() as s:
        account = _account(s)
        income_tax.seed_default_brackets(s)
    with recording(connector, web) as s:
        rule = recurring.create_rule(
            RecurringRuleCreate(
                kind="fixed", description="Rent", amount_cents=5, from_account=account.id
            ),
            s,
        )
    with recording(connector, web) as s:
        for period in ("2026-01", "2026-02"):
            recurring.post_rule(rule.id, period, s)
    with recording(connector, web) as s:
        first, second = sorted(s.txns.all(), key=lambda t: t.id)
        ledger.resolve_txn(first.id, s, resolved_txn_id=second.id)
        ledger.add_txn_note(second.id, "Olá", s)

    for delete_txns in (True, False):
        before = data()
        with recording(connector, web) as s:
            recurring.delete_rule(rule.id, s, delete_txns=delete_txns)
        after = data()
        undo_last()
        assert data() == before
        undo_last()
        assert data() == after
        undo_last()
        assert data() == before

    with recording(connector, web) as s:
        income_tax.replace_brackets([(0, 5, 0.1)], s)
    undo_last()
    assert data() == before
