import re
from typing import Any

import pytest
from fastapi.testclient import TestClient

from patrimonio_core.memory import InMemoryStorage
from patrimonio_core.models import Change, ChangedRow, HistoryEntry, Maker
from patrimonio_core.money import fmt_eur
from patrimonio_core.recording import RECORDED, recording
from patrimonio_core.schemas import (
    AccountCreate,
    InstrumentCreate,
    RecurringRuleCreate,
    TradeCreate,
    TxnCreate,
)
from patrimonio_core.services import accounts, agents, ledger, recurring, stocks
from patrimonio_web_client.history import HIDDEN_FIELDS, details, sentence
from patrimonio_web_client.i18n import SUPPORTED_LOCALES, translate

pytestmark = pytest.mark.integration

_WEB = Maker(made_by="web")


def _account(storage: InMemoryStorage) -> int:
    data = AccountCreate(code="CC", name="CC", tier="immediate", opening_date="2024-01-01")
    with recording(storage, _WEB) as s:
        return accounts.create_account(data, s).id


def _entry(storage: InMemoryStorage, comment: str = "Lunch <b>", maker: Maker = _WEB) -> int:
    data = TxnCreate(date="2026-01-05", from_account=1, amount_cents=1_200, comment=comment)
    with recording(storage, maker) as s:
        return ledger.create_txn(data, s).id


def _rules(storage: InMemoryStorage, *descriptions: str) -> None:
    for description in descriptions:
        data = RecurringRuleCreate(kind="fixed", description=description, amount_cents=100)
        with recording(storage, _WEB) as s:
            recurring.create_rule(data.model_copy(update={"from_account": 1}), s)


def _sentences(text: str) -> list[str]:
    return re.findall(r"<summary[^>]*>(.*?)</summary>", text, re.S)


def _last(storage: InMemoryStorage) -> int:
    return storage.changes.page(None, 0, 1)[0].id


@pytest.mark.parametrize("locale", SUPPORTED_LOCALES)
def test_everything_in_the_history_has_a_name(locale: str) -> None:
    keys = [f"history.entity.{name}" for name in RECORDED]
    fields = {name for entity in RECORDED.values() for name in entity.model.model_fields}
    keys += [f"history.field.{name}" for name in fields - HIDDEN_FIELDS - {"token_hash"}]
    assert [key for key in keys if translate(locale, key) == key] == []


_ROWS: dict[str, tuple[dict[str, Any], str]] = {
    "accounts": ({"code": "CC", "tier": "immediate", "account_type": "checking"}, "CC"),
    "valuations": ({"account_id": 1, "period": "2026-01", "balance_cents": 5}, "CC · 2026-01"),
    "txns": ({"comment": None, "category": None, "amount_cents": 500}, fmt_eur(500)),
    "txn_notes": ({"txn_id": 1, "text": "x" * 70}, "x" * 59 + "…"),
    "recurring_rules": ({"description": "Rent", "kind": "fixed", "active": True}, "Rent"),
    "recurring_events": (
        {"rule_id": 9, "period": "2026-01", "status": "skipped", "txn_id": None},
        "#9 · 2026-01",  # nothing is known of that rule any more
    ),
    "instruments": ({"ticker": "FDJ"}, "FDJ"),
    "trades": ({"kind": "sell", "qty": 3, "instrument_id": 1, "date": "2026-01-05"}, "FDJ · 2026"),
    "prices": (
        {"instrument_id": 1, "as_of": "2026-01-05", "price_cents": 5},
        "FDJ · " + fmt_eur(5),
    ),
    "usd_events": (
        {
            "kind": "vesting",
            "qty": None,
            "instrument_id": None,
            "date": "2026-01-05",
            "gross_usd_cents": 500,
        },
        "Vesting · 2026-01-05",
    ),
    "payslips": ({"person_id": 1, "period": "2026-12", "withholding_rate": 0.1}, "Ana · 2026-12"),
    "people": ({"name": "Ana", "withholding_rate": 0.1}, "Ana"),
    "agents": ({"name": "Claude", "client_id": "claude-1"}, "Claude"),
    "tax_brackets": ({"lower_cents": 0, "upper_cents": 5, "rate": 0.1}, ""),
    "expected_yields": ({"account_id": 1, "annual_rate": 0.03}, "CC"),
    "settings": ({"key": "pfu", "value": "0.31"}, "PFU"),
    "category_groups": ({"category": "Travel", "group": "leisure"}, "Travel"),
}


@pytest.mark.parametrize("locale", SUPPORTED_LOCALES)
@pytest.mark.parametrize("entity", RECORDED)
def test_every_kind_of_change_can_be_told(entity: str, locale: str) -> None:
    state, name = _ROWS[entity]
    for before, after in ((None, state), (state, None), (state, state | {"name": "New"})):
        row = ChangedRow(change_id=1, entity=entity, key="1", before=before, after=after)
        entry = HistoryEntry(
            change=Change(id=1, made_by="web"),
            kind="change",
            undoable=True,
            rows=[row],
            names={"accounts/1": "CC", "instruments/1": "FDJ", "people/1": "Ana"},
        )
        said = sentence(entry, locale)
        assert (name if after != state | {"name": "New"} or "name" not in state else "New") in said
        shown = repr(details(entry, locale))
        assert "history." not in said + shown
        assert not re.search(r"(tier|kind|account_type)\.", said + shown)


def test_the_history_is_a_tab_of_the_settings(client: TestClient, storage: InMemoryStorage) -> None:
    assert "Nenhuma mudança ainda." in client.get("/settings").text
    _account(storage)
    _entry(storage)
    page = client.get("/settings").text
    assert 'data-tab="history"' in page
    assert _sentences(page) == [
        f"Adicionou movimento: Lunch &lt;b&gt; · {fmt_eur(1_200)}",
        "Adicionou conta: CC",
    ]


def test_what_each_change_says(client: TestClient, storage: InMemoryStorage) -> None:
    _account(storage)
    _rules(storage, "Rent", "Gym", "Phone", "Water", "Gas")
    with recording(storage, _WEB) as s:
        recurring.post_all_pending("2026-03", s)
    text = client.get(f"/settings/history/{_last(storage)}").text
    assert text.count("Movimento: ") == 5
    assert "Regra recorrente: " not in text  # it would say the same as each entry
    with recording(storage, _WEB) as s:
        recurring.skip_rule(1, "2026-04", s)
    with recording(storage, _WEB) as s:
        recurring.finish_rule(1, s)
    with recording(storage, _WEB) as s:
        recurring.delete_rule(2, s, delete_txns=True)
    with recording(storage, _WEB) as s:
        stocks.create_instrument(InstrumentCreate(ticker="FDJ"), s)
        data = TradeCreate(instrument_id=1, kind="buy", date="2026-01-05", qty=3, price_cents=100)
        stocks.record_trade(data, s)
    assert client.put("/none").status_code == 404
    client.post("/settings", data={"pfu": "0.31"})
    client.post("/settings/tax-brackets/reset")
    client.cookies.set("locale", "en")
    assert _sentences(client.get("/settings/history").text)[:7] == [
        "Added income tax brackets",
        "Changed setting: PFU rate",
        "Added euro stock trade: Buy 3 FDJ · 2026-01-05",
        "Removed recurring rule: Gym",
        "Changed recurring rule: Rent",
        "Skipped recurring rule: Rent · 2026-04",
        "Posted recurring rule: Rent, Gym, Phone and 2 more · 2026-03",
    ]


def test_the_values_of_a_change(client: TestClient, storage: InMemoryStorage) -> None:
    _account(storage)
    _entry(storage)
    client.patch("/transactions/1/field/amount_cents", data={"value": "15,50"})
    text = client.get(f"/settings/history/{_last(storage)}").text
    assert re.findall(r"<td>(.*?)</td>", text) == ["Valor", fmt_eur(1_200), fmt_eur(1_550)]
    text = client.get("/settings/history/2").text  # added: whatever has something
    assert re.findall(r"<td>(.*?)</td>", text) == (
        ["Data", "—", "2026-01-05", "De", "—", "CC", "Valor", "—", fmt_eur(1_200)]
        + ["Descrição", "—", "Lunch &lt;b&gt;", "A resolver", "—", "Não"]
    )


def test_undoing_and_redoing(client: TestClient, storage: InMemoryStorage) -> None:
    _account(storage)
    txn = _entry(storage, "Lunch")
    client.delete(f"/transactions/{txn}")
    assert storage.txns.all() == []

    table = client.post("/settings/history/3/undo").text
    assert [t.comment for t in storage.txns.all()] == ["Lunch"]
    removed = f"Removeu movimento: Lunch · {fmt_eur(1_200)}"
    assert _sentences(table)[:2] == [f"Desfez “{removed}”", removed]
    assert table.count('class="undone"') == 1
    assert "hx-swap-oob" not in table

    table = client.post("/settings/history/4/undo").text
    assert storage.txns.all() == []
    assert _sentences(table)[0] == f"Refez “{removed}”"


def test_a_later_change_is_in_the_way(client: TestClient, storage: InMemoryStorage) -> None:
    _account(storage)
    _entry(storage, "Lunch")
    refused = client.post("/settings/history/1/undo")
    assert refused.status_code == 422
    what = f"Adicionou movimento: Lunch · {fmt_eur(1_200)}"
    assert refused.text.startswith(f"Desfaça antes esta mudança mais recente: {what} (20")
    assert len(storage.accounts.all()) == 1
    assert client.post("/settings/history/9/undo").status_code == 404


def test_the_other_tabs_follow_an_undoing(client: TestClient, storage: InMemoryStorage) -> None:
    client.post("/settings", data={"pfu": "0.31"})
    text = client.post("/settings/history/1/undo").text
    assert re.search(r'id="settings-form"[^>]*hx-swap-oob="true"', text)
    assert 'value="0.30"' in text

    client.post("/settings/tax-brackets/reset")
    text = client.post(f"/settings/history/{_last(storage)}/undo").text
    assert re.search(r'id="tax-brackets"[^>]*hx-swap-oob="true"', text)

    person = {"name": "Ana", "gross_str": "1", "net_before_taxes_str": "1", "net_taxable_str": "1"}
    client.post(
        "/settings/people", data={**person, "net_taxable_avg_str": "1", "withholding_str": "10"}
    )
    assert len(storage.people.all()) == 1
    text = client.post(f"/settings/history/{_last(storage)}/undo").text
    assert re.search(r'id="salaries"[^>]*hx-swap-oob="true"', text)
    assert "hx-swap-oob" not in client.get("/settings").text


def test_changes_of_one_agent(client: TestClient, storage: InMemoryStorage) -> None:
    client.post("/settings/agents", data={"name": "Claude"})
    (agent,) = agents.list_agents(storage)
    _account(storage)
    _entry(storage, "Mine", Maker(made_by=agent.client_id, agent_name="Claude"))
    client.delete(f"/settings/agents/{agent.id}")

    page = client.get("/settings").text
    assert _sentences(page)[0] == "Revogou agente: Claude"
    assert f"Claude ({agent.client_id})</option>" in page
    text = client.get("/settings/history", params={"made_by": agent.client_id}).text
    assert _sentences(text) == [f"Adicionou movimento: Mine · {fmt_eur(1_200)}"]
    assert f'title="{agent.client_id}">Claude</td>' in text
    assert client.post("/settings/history/1/undo").text == (
        "Adicionar e revogar agentes não pode ser desfeito."
    )


def test_few_changes_at_first(client: TestClient, storage: InMemoryStorage) -> None:
    _account(storage)
    for number in range(11):
        _entry(storage, f"E{number}")
    text = client.get("/settings/history?made_by=web").text
    assert len(_sentences(text)) == 10
    assert "Mostrar mais (2)" in text
    assert "/settings/history?made_by=web&amp;shown=50" in text
    text = client.get("/settings/history?made_by=web&shown=50").text
    assert len(_sentences(text)) == 12
    assert "Mostrar menos" in text
