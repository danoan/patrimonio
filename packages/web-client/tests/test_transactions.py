import html
import re
from datetime import date

import pytest
from fastapi.testclient import TestClient

from patrimonio_core.memory import InMemoryStorage
from patrimonio_core.models import Account, Maker, Txn
from patrimonio_core.money import fmt_eur
from patrimonio_core.periods import current_period, shift_period
from patrimonio_core.recording import recording
from patrimonio_core.schemas import AgentCreate, TxnCreate
from patrimonio_core.services.agents import create_agent
from patrimonio_core.services.ledger import add_txn_note, create_txn, require_txn
from patrimonio_core.storage import Storage

# Without dates, the page shows the current month.
ALL_ENTRIES = "/transactions?date_from=&date_to="


def _seed_account(
    storage: Storage, code: str, tier: str = "immediate", opening: int = 0
) -> Account:
    a = Account(code=code, name=code, tier=tier, opening_cents=opening, opening_date="2024-01-01")
    return storage.accounts.save(a)


@pytest.mark.integration
def test_post_movement_returns_ledger_fragment(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "CC1", opening=0)
    response = client.post(
        "/transactions",
        data={
            "date": "2024-06-01",
            "to_account": str(acc.id),
            "amount_str": "100.00",
            "comment": "Test",
        },
    )
    assert response.status_code == 200
    assert "Test" in response.text


@pytest.mark.integration
def test_post_movement_updates_balance(client: TestClient, storage: Storage) -> None:
    from patrimonio_core.services.balances import balance

    acc = _seed_account(storage, "CC2", opening=50000)
    client.post(
        "/transactions",
        data={
            "date": "2024-06-01",
            "to_account": str(acc.id),
            "amount_str": "200.00",
        },
    )
    assert balance(acc.id, storage) == 50000 + 20000


@pytest.mark.integration
def test_get_transactions_page(client: TestClient, storage: Storage) -> None:
    response = client.get("/transactions")
    assert response.status_code == 200
    assert '<h1 class="page-title">Lançamentos</h1>' in response.text
    tabs = re.findall(r'data-tab="([\w-]+)"', response.text)
    kinds = [f"{status}-{k}" for status in ("active", "finished") for k in ("fixed", "installment")]
    groups = [["entries", "recurring"], ["active", "finished"], kinds]
    groups += [["rule-payment", "rule-schedule", "rule-details"]]
    assert sorted(tabs) == sorted(tab for group in groups for tab in group)
    assert 'href="/recurring"' not in response.text


@pytest.mark.integration
def test_transactions_lists_recent_transactions(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "CC3", opening=0)
    client.post(
        "/transactions",
        data={
            "date": "2024-06-01",
            "to_account": str(acc.id),
            "amount_str": "50.00",
            "comment": "June salary",
        },
    )
    response = client.get(ALL_ENTRIES)
    assert "June salary" in response.text


@pytest.mark.integration
def test_transactions_filters_by_date_range(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "CC4", opening=0)
    client.post(
        "/transactions",
        data={
            "date": "2024-01-01",
            "to_account": str(acc.id),
            "amount_str": "10.00",
            "comment": "January",
        },
    )
    client.post(
        "/transactions",
        data={
            "date": "2024-12-01",
            "to_account": str(acc.id),
            "amount_str": "20.00",
            "comment": "December",
        },
    )
    response = client.get("/transactions", params={"date_from": "2024-06-01"})
    assert "December" in response.text
    assert "January" not in response.text


@pytest.mark.integration
def test_transactions_htmx_request_returns_fragment_only(
    client: TestClient, storage: Storage
) -> None:
    response = client.get("/transactions", headers={"HX-Request": "true"})
    assert response.status_code == 200
    assert "sidebar__logo" not in response.text
    assert 'id="ledger"' in response.text


@pytest.mark.integration
def test_transactions_plain_get_returns_full_page(client: TestClient, storage: Storage) -> None:
    response = client.get("/transactions")
    assert response.status_code == 200
    assert "sidebar__logo" in response.text


@pytest.mark.integration
def test_delete_transaction_removes_it(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "CC6", opening=0)
    post_response = client.post(
        "/transactions",
        data={
            "date": "2024-06-01",
            "to_account": str(acc.id),
            "amount_str": "75.00",
            "comment": "To remove",
        },
    )
    assert "To remove" in post_response.text
    txn_id = next(x.id for x in storage.txns.all() if x.comment == "To remove")

    delete_response = client.request("DELETE", f"/transactions/{txn_id}")
    assert delete_response.status_code == 200
    assert "To remove" not in delete_response.text

    list_response = client.get("/transactions")
    assert "To remove" not in list_response.text


@pytest.mark.integration
def test_post_movement_with_needs_resolution_checkbox(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "CC7", opening=0)
    response = client.post(
        "/transactions",
        data={
            "date": "2024-06-01",
            "to_account": str(acc.id),
            "amount_str": "50.00",
            "comment": "Lent money",
            "needs_resolution": "on",
        },
    )
    assert response.status_code == 200
    txn = next((x for x in storage.txns.all() if x.comment == "Lent money"), None)
    assert txn is not None
    assert txn.needs_resolution == 1


@pytest.mark.integration
def test_toggle_needs_resolution_route(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "CC8", opening=0)
    client.post(
        "/transactions",
        data={"date": "2024-06-01", "to_account": str(acc.id), "amount_str": "10.00"},
    )
    txn = next(iter(storage.txns.all()), None)
    assert txn is not None

    response = client.patch(f"/transactions/{txn.id}/needs-resolution?needs_resolution=true")
    assert response.status_code == 200
    txn = require_txn(txn.id, storage)
    assert txn.needs_resolution == 1

    response = client.patch(f"/transactions/{txn.id}/needs-resolution?needs_resolution=false")
    assert response.status_code == 200
    txn = require_txn(txn.id, storage)
    assert txn.needs_resolution == 0


@pytest.mark.integration
def test_resolve_edit_route_renders_modal(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "CC9", opening=0)
    client.post(
        "/transactions",
        data={"date": "2024-06-01", "to_account": str(acc.id), "amount_str": "10.00"},
    )
    txn = next(iter(storage.txns.all()), None)
    assert txn is not None

    response = client.get(f"/transactions/{txn.id}/resolve/edit")
    assert response.status_code == 200
    assert 'id="resolve-modal"' in response.text


@pytest.mark.integration
def test_resolve_candidates_excludes_self_and_filters(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "CC10", opening=0)
    client.post(
        "/transactions",
        data={
            "date": "2024-06-01",
            "to_account": str(acc.id),
            "amount_str": "10.00",
            "comment": "Rent",
        },
    )
    client.post(
        "/transactions",
        data={
            "date": "2024-06-02",
            "to_account": str(acc.id),
            "amount_str": "20.00",
            "comment": "Groceries",
        },
    )
    aluguel = next((x for x in storage.txns.all() if x.comment == "Rent"), None)
    assert aluguel is not None

    response = client.get(f"/transactions/{aluguel.id}/resolve/candidates", params={"q": "Rent"})
    assert response.status_code == 200
    assert "Rent" not in response.text
    assert "Groceries" not in response.text

    response = client.get(
        f"/transactions/{aluguel.id}/resolve/candidates", params={"q": "Groceries"}
    )
    assert "Groceries" in response.text


@pytest.mark.integration
def test_post_resolve_with_pair_succeeds(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "CC11", opening=0)
    client.post(
        "/transactions",
        data={"date": "2024-06-01", "to_account": str(acc.id), "amount_str": "10.00"},
    )
    client.post(
        "/transactions",
        data={"date": "2024-06-02", "to_account": str(acc.id), "amount_str": "10.00"},
    )
    txns = storage.txns.all()
    a, b = txns[0], txns[1]

    response = client.post(f"/transactions/{a.id}/resolve", data={"resolved_txn_id": str(b.id)})
    assert response.status_code == 200
    a = require_txn(a.id, storage)
    assert a.resolved_txn_id == b.id


@pytest.mark.integration
def test_post_resolve_with_note_succeeds(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "CC12", opening=0)
    client.post(
        "/transactions",
        data={"date": "2024-06-01", "to_account": str(acc.id), "amount_str": "10.00"},
    )
    txn = next(iter(storage.txns.all()), None)
    assert txn is not None

    response = client.post(f"/transactions/{txn.id}/resolve", data={"resolution_note": "Forgiven"})
    assert response.status_code == 200
    txn = require_txn(txn.id, storage)
    assert txn.resolution_note == "Forgiven"


@pytest.mark.integration
def test_post_resolve_requires_one_field_returns_error(
    client: TestClient, storage: Storage
) -> None:
    acc = _seed_account(storage, "CC13", opening=0)
    client.post(
        "/transactions",
        data={"date": "2024-06-01", "to_account": str(acc.id), "amount_str": "10.00"},
    )
    txn = next(iter(storage.txns.all()), None)
    assert txn is not None

    response = client.post(f"/transactions/{txn.id}/resolve", data={})
    assert response.status_code == 200
    assert response.headers["HX-Retarget"] == "#resolve-modal-container"
    assert response.headers["HX-Reswap"] == "innerHTML"


@pytest.mark.integration
def test_delete_resolve_clears_link(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "CC14", opening=0)
    client.post(
        "/transactions",
        data={"date": "2024-06-01", "to_account": str(acc.id), "amount_str": "10.00"},
    )
    client.post(
        "/transactions",
        data={"date": "2024-06-02", "to_account": str(acc.id), "amount_str": "10.00"},
    )
    txns = storage.txns.all()
    a, b = txns[0], txns[1]
    client.post(f"/transactions/{a.id}/resolve", data={"resolved_txn_id": str(b.id)})

    response = client.request("DELETE", f"/transactions/{a.id}/resolve")
    assert response.status_code == 200
    a = require_txn(a.id, storage)
    assert a.resolved_txn_id is None


@pytest.mark.integration
def test_delete_transaction_that_is_a_resolved_pair_clears_dependent(
    client: TestClient, storage: Storage
) -> None:
    acc = _seed_account(storage, "CC15", opening=0)
    client.post(
        "/transactions",
        data={"date": "2024-06-01", "to_account": str(acc.id), "amount_str": "10.00"},
    )
    client.post(
        "/transactions",
        data={"date": "2024-06-02", "to_account": str(acc.id), "amount_str": "10.00"},
    )
    txns = storage.txns.all()
    a, b = txns[0], txns[1]
    client.post(f"/transactions/{a.id}/resolve", data={"resolved_txn_id": str(b.id)})

    response = client.request("DELETE", f"/transactions/{b.id}")
    assert response.status_code == 200
    a = require_txn(a.id, storage)
    assert a.resolved_txn_id is None


@pytest.mark.integration
def test_ledger_splits_pending_and_regular_tables(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "CC17", opening=0)
    client.post(
        "/transactions",
        data={
            "date": "2024-06-01",
            "to_account": str(acc.id),
            "amount_str": "10.00",
            "comment": "Loan",
            "needs_resolution": "on",
        },
    )
    client.post(
        "/transactions",
        data={
            "date": "2024-06-02",
            "to_account": str(acc.id),
            "amount_str": "20.00",
            "comment": "Regular purchase",
        },
    )

    response = client.get(ALL_ENTRIES)
    assert response.status_code == 200
    pending_pos = response.text.index("Loan")
    regular_pos = response.text.index("Regular purchase")
    assert pending_pos < regular_pos


@pytest.mark.integration
def test_resolved_txn_moves_from_pending_to_regular_table(
    client: TestClient, storage: Storage
) -> None:
    acc = _seed_account(storage, "CC18", opening=0)
    client.post(
        "/transactions",
        data={
            "date": "2024-06-01",
            "to_account": str(acc.id),
            "amount_str": "10.00",
            "comment": "Lent money",
            "needs_resolution": "on",
        },
    )
    txn = next((x for x in storage.txns.all() if x.comment == "Lent money"), None)
    assert txn is not None

    before = client.get("/transactions")
    ledger = before.text.split('id="ledger"')[1]
    assert ledger.index(">A resolver<") < ledger.index("Lent money") < ledger.index(">Movimentos<")

    response = client.post(f"/transactions/{txn.id}/resolve", data={"resolution_note": "Paid"})
    assert response.status_code == 200
    assert response.text.index("Movimentos") < response.text.index("Lent money")
    assert "A resolver" not in response.text  # nothing is left in that table


@pytest.mark.integration
def test_resolve_via_account_statement_view(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "CC16", opening=0)
    client.post(
        "/transactions",
        data={"date": "2024-06-01", "to_account": str(acc.id), "amount_str": "10.00"},
    )
    txn = next(iter(storage.txns.all()), None)
    assert txn is not None

    response = client.post(
        f"/transactions/{txn.id}/resolve",
        params={"view": "statement", "account_id": acc.id},
        data={"resolution_note": "Forgiven"},
    )
    assert response.status_code == 200
    assert 'id="account-statement"' in response.text
    txn = require_txn(txn.id, storage)
    assert txn.resolution_note == "Forgiven"


@pytest.mark.integration
def test_notes_modal_shows_empty_state(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "CC19", opening=0)
    client.post(
        "/transactions",
        data={"date": "2024-06-01", "to_account": str(acc.id), "amount_str": "10.00"},
    )
    txn = next(iter(storage.txns.all()), None)
    assert txn is not None

    response = client.get(f"/transactions/{txn.id}/notes")
    assert response.status_code == 200
    assert 'id="notes-modal"' in response.text


@pytest.mark.integration
def test_post_txn_note_adds_it_and_updates_badge(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "CC20", opening=0)
    client.post(
        "/transactions",
        data={"date": "2024-06-01", "to_account": str(acc.id), "amount_str": "10.00"},
    )
    txn = next(iter(storage.txns.all()), None)
    assert txn is not None

    response = client.post(f"/transactions/{txn.id}/notes", data={"text": "First note"})
    assert response.status_code == 200
    assert "First note" in response.text
    assert f'id="txn-notes-badge-{txn.id}"' in response.text
    assert 'hx-swap-oob="true"' in response.text


@pytest.mark.integration
def test_post_txn_note_blank_returns_error(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "CC21", opening=0)
    client.post(
        "/transactions",
        data={"date": "2024-06-01", "to_account": str(acc.id), "amount_str": "10.00"},
    )
    txn = next(iter(storage.txns.all()), None)
    assert txn is not None

    response = client.post(f"/transactions/{txn.id}/notes", data={"text": "  "})
    assert response.status_code == 200
    assert "editable-error" in response.text


@pytest.mark.integration
def test_delete_txn_note_removes_it(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "CC22", opening=0)
    client.post(
        "/transactions",
        data={"date": "2024-06-01", "to_account": str(acc.id), "amount_str": "10.00"},
    )
    txn = next(iter(storage.txns.all()), None)
    assert txn is not None
    client.post(f"/transactions/{txn.id}/notes", data={"text": "To remove"})
    note = next((x for x in storage.txn_notes.all() if x.txn_id == txn.id), None)
    assert note is not None

    response = client.request("DELETE", f"/transactions/{txn.id}/notes/{note.id}")
    assert response.status_code == 200
    assert "To remove" not in response.text


@pytest.mark.integration
def test_notes_badge_appears_in_ledger_and_statement(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "CC23", opening=0)
    client.post(
        "/transactions",
        data={"date": "2024-06-01", "to_account": str(acc.id), "amount_str": "10.00"},
    )
    txn = next(iter(storage.txns.all()), None)
    assert txn is not None
    client.post(f"/transactions/{txn.id}/notes", data={"text": "A note"})

    ledger_response = client.get(ALL_ENTRIES)
    assert f'id="txn-notes-badge-{txn.id}"' in ledger_response.text

    statement_response = client.get("/accounts/CC23")
    assert f'id="txn-notes-badge-{txn.id}"' in statement_response.text


@pytest.mark.integration
def test_an_entry_is_added_in_the_first_row(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "ROW", opening=0)
    page = client.get("/transactions", params={"date_from": "2024-06-01"}).text
    row = page.split("<tr data-new-row hidden>")[1].split("</tr>")[0]
    data = {
        "date": "2024-06-02",
        "comment": "New entry",
        "category": "",
        "tags": "",
        "from_account": "",
        "to_account": str(acc.id),
        "amount_str": "1.234,56",
        "needs_resolution": "on",
    }
    assert set(re.findall(r'name="(\w+)"', row)) == set(data)
    # The dates chosen in the filter still apply afterwards.
    url = html.unescape(re.findall(r'hx-post="([^"]+)"', row)[0])
    client.post(url, data={**data, "date": "2024-05-01", "comment": "Too early"})
    del data["needs_resolution"]
    text = client.post(url, data=data).text
    regular = text.split("<tr data-new-row hidden>")[1]
    assert "New entry" in regular
    assert "Too early" not in regular
    assert [t.amount_cents for t in storage.txns.all()] == [123_456, 123_456]


@pytest.mark.integration
def test_entries_of_last_month_this_month_or_custom_dates(
    client: TestClient, storage: Storage
) -> None:
    acc = _seed_account(storage, "DATES", opening=0)
    this_month = current_period()
    last_month, next_month = shift_period(this_month, -1), shift_period(this_month, 1)
    periods = [next_month, this_month, last_month, "2020-02"]
    for period in periods:
        form = {"date": f"{period}-15", "to_account": acc.id, "amount_str": "1", "comment": period}
        client.post("/transactions", data=form)

    def shown(page: str) -> list[str]:
        rows = page.split("<tr data-new-row hidden>")[1]
        return [p for p in periods if f">{p}</td>" in rows]

    def chosen(page: str) -> list[str]:
        dates = page.split('id="ledger"')[1].split('role="group"')[0]
        return re.findall(r'btn--small active"[^>]*>([^<]+)<', dates)

    page = client.get(ALL_ENTRIES, headers={"HX-Request": "true"}).text
    assert shown(page) == periods
    assert chosen(page) == ["Tudo"]
    urls = re.findall(r'hx-get="(/transactions\?date_from=[^"]+)"[^>]*>(?!Nada|Conta)', page)
    names = ("Mês passado", "Mês atual", "Próximo mês", "Tudo")
    choices = (last_month, this_month, next_month, "all")
    for url, period, name in zip(urls, choices, names, strict=True):
        page = client.get(html.unescape(url), headers={"HX-Request": "true"}).text
        expected = periods if period == "all" else [period]
        assert (shown(page), chosen(page)) == (expected, [name])

    page = client.get("/transactions", params={"date_from": "", "date_to": "2020-12-31"}).text
    assert shown(page) == ["2020-02"]
    assert chosen(page) == ["Personalizado: … &rarr; 2020-12-31"]
    page = client.get("/transactions", params={"date_to": "2019-12-31"}).text
    assert "Nenhum movimento nessas datas." in page


def _add_entries(storage: Storage, count: int, day: str = "2026-01-15") -> None:
    for number in range(count):
        storage.txns.save(Txn(date=day, amount_cents=100, comment=f"Entry {number}"))


def _last_row(page: str) -> tuple[str, str]:
    """What the last row of the entries says, and the address it loads."""
    button = page.split('id="ledger"')[1].split("</table>")[-2].rsplit("<button", 1)[1]
    found = re.search(r'hx-get="([^"]+)"[^>]*>([^<]*)', button)
    assert found
    return found[2], html.unescape(found[1])


@pytest.mark.integration
def test_few_entries_at_first_and_more_on_request(client: TestClient, storage: Storage) -> None:
    _add_entries(storage, 45)
    url, seen = "/transactions?date_from=2026-01-01", list[tuple[int, str]]()
    for _ in range(5):
        page = client.get(url, headers={"HX-Request": "true"}).text
        text, url = _last_row(page)
        assert "date_from=2026-01-01" in url
        seen.append((page.count("Entry "), text))
    assert seen == [
        (5, "Mostrar mais (40)"),
        (20, "Mostrar mais (25)"),
        (40, "Mostrar mais (5)"),
        (45, "Mostrar menos"),
        (5, "Mostrar mais (40)"),
    ]


@pytest.mark.integration
def test_five_entries_need_no_last_row(client: TestClient, storage: Storage) -> None:
    _add_entries(storage, 5)
    page = client.get(ALL_ENTRIES, headers={"HX-Request": "true"}).text
    assert page.count("Entry ") == 5
    assert "Mostrar" not in page


@pytest.mark.integration
def test_more_entries_than_a_page_of_the_api(client: TestClient, storage: Storage) -> None:
    _add_entries(storage, 510)
    page = client.get(f"{ALL_ENTRIES}&shown=505", headers={"HX-Request": "true"}).text
    assert len(set(re.findall(r"Entry \d+", page))) == 505
    assert _last_row(page)[0] == "Mostrar mais (5)"


@pytest.mark.integration
def test_the_rows_shown_stay_after_a_change(client: TestClient, storage: Storage) -> None:
    _add_entries(storage, 30)
    page = client.get(f"{ALL_ENTRIES}&shown=20", headers={"HX-Request": "true"}).text
    delete = re.search(r'hx-delete="([^"]+)"', page)
    assert delete
    page = client.delete(html.unescape(delete[1])).text
    assert page.count("Entry ") == 20
    assert _last_row(page)[0] == "Mostrar mais (9)"


@pytest.mark.integration
@pytest.mark.parametrize(
    ("day", "rows"), [("2026-01-16", 5), ("2026-01-15", 5), ("2026-01-14", 40), ("2025-12-31", 5)]
)
def test_a_new_entry_is_shown_if_in_the_dates(
    client: TestClient, storage: Storage, day: str, rows: int
) -> None:
    _add_entries(storage, 30)
    _add_entries(storage, 15, "2026-01-10")
    account = _seed_account(storage, "A")
    page = client.post(
        "/transactions?date_from=2026-01-01",
        data={"date": day, "amount_str": "1", "comment": "Added", "to_account": account.id},
    ).text
    assert page.count("Entry ") + page.count("Added") == rows
    assert ("Added" in page) == (day > "2026")


@pytest.mark.integration
def test_entries_to_resolve_have_a_last_row_too(client: TestClient, storage: Storage) -> None:
    for _ in range(6):
        storage.txns.save(Txn(date="2026-01-15", amount_cents=100, needs_resolution=True))
    page = client.get("/transactions", headers={"HX-Request": "true"}).text
    table = page.split('id="entries-to-resolve" data-few-rows')[1].split("</table>")[0]
    assert table.count("<tr data-row>") == 6  # app.js hides the sixth
    assert 'data-more="Mostrar mais ({count})"' in table


@pytest.mark.integration
def test_a_new_entry_is_dated_today_at_first(client: TestClient) -> None:
    page = client.get("/transactions?date_from=2024-01-01&date_to=2024-01-31").text
    row = page.split("<tr data-new-row hidden>")[1].split("</tr>")[0]
    assert f'name="date" value="{date.today().isoformat()}"' in row


@pytest.mark.integration
def test_the_page_opens_on_the_current_month(client: TestClient, storage: Storage) -> None:
    storage.txns.save(Txn(date=f"{current_period()}-01", amount_cents=100, comment="Recent one"))
    storage.txns.save(Txn(date="2020-01-01", amount_cents=100, comment="Old one"))
    page = client.get("/transactions").text
    assert "Recent one" in page
    assert "Old one" not in page
    assert re.search(r'btn--small active"[^>]*>Mês atual<', page)

    page = client.get(ALL_ENTRIES).text
    assert "Old one" in page
    assert re.search(r'btn--small active"[^>]*>Tudo<', page)
    # What the table is loaded again with still means all of them.
    assert 'hx-get="/transactions?view=ledger&amp;date_from=&amp;date_to=&amp;shown=5"' in page


@pytest.mark.integration
def test_finding_entries(client: TestClient, storage: Storage) -> None:
    a, b = _seed_account(storage, "ONE"), _seed_account(storage, "TWO")
    for comment, category, account in (
        ("Market", "Food", a),
        ("Bakery", "Food", b),
        ("Rent", "Housing", a),
    ):
        txn = Txn(date="2024-01-01", amount_cents=1, comment=comment, category=category)
        storage.txns.save(txn.model_copy(update={"from_account": account.id}))

    def found(filters: str) -> set[str]:
        page = client.get(f"{ALL_ENTRIES}&{filters}", headers={"HX-Request": "true"}).text
        return {name for name in ("Market", "Bakery", "Rent") if f">{name}</td>" in page}

    assert found("q=&category=&account=") == {"Market", "Bakery", "Rent"}
    assert found("q=BAK") == {"Bakery"}
    assert found("category=Food") == {"Market", "Bakery"}
    assert found(f"category=Food&account={a.id}") == {"Market"}
    page = client.get(f"{ALL_ENTRIES}&q=zzz&account={a.id}").text
    assert "Nenhum movimento encontrado." in page
    assert 'name="q" value="zzz"' in page
    assert f'<option value="{a.id}" selected>ONE</option>' in page

    # The filters stay after a change.
    page = client.get(f"{ALL_ENTRIES}&category=Food").text
    delete = re.search(r'hx-delete="([^"]+)"', page)
    assert delete
    page = client.delete(html.unescape(delete[1])).text
    assert ">Rent</td>" not in page


@pytest.mark.integration
def test_an_entry_added_out_of_sight_is_announced(client: TestClient, storage: Storage) -> None:
    account = _seed_account(storage, "OUT")
    entry = {
        "date": "2024-01-15",
        "amount_str": "1",
        "category": "Food",
        "from_account": account.id,
    }

    def announced(query: str) -> bool:
        response = client.post(f"/transactions?{query}", data=entry)
        return response.headers.get("X-Message") == "savedElsewhere"

    assert not announced("date_from=&date_to=")
    assert not announced("date_from=2024-01-01&date_to=2024-01-31&category=Food")
    assert announced("date_from=2024-02-01&date_to=2024-02-29")
    assert announced("date_from=&date_to=&category=Housing")


@pytest.mark.integration
def test_amounts_show_where_the_money_goes(client: TestClient, storage: Storage) -> None:
    a, b = _seed_account(storage, "A"), _seed_account(storage, "B")
    txn = Txn(date="2024-01-01", amount_cents=100)
    into = storage.txns.save(txn.model_copy(update={"to_account": a.id}))
    storage.txns.save(txn.model_copy(update={"from_account": a.id}))
    storage.txns.save(txn.model_copy(update={"from_account": a.id, "to_account": b.id}))
    page = client.get(ALL_ENTRIES).text
    amounts = re.findall(r'class="editable-cell num nowrap ?(\w*)"[^>]*>([^<]*)<', page)
    assert [(style, text[0]) for style, text in amounts] == [("", "1"), ("neg", "−"), ("pos", "+")]
    editor = client.get(f"/transactions/{into.id}/field/amount_cents/edit?view=ledger").text
    assert 'data-original="+1,00' in editor  # shown again if the edit is cancelled


@pytest.mark.integration
def test_known_categories_and_tags_are_suggested(client: TestClient, storage: Storage) -> None:
    txn = Txn(date="2024-01-01", amount_cents=1, category="Food", tags="home, trip")
    txn = storage.txns.save(txn)
    page = client.get("/transactions").text
    assert '<datalist id="known-categories"><option value="Food"></option></datalist>' in page
    assert '<option value="home"></option><option value="trip"></option></datalist>' in page
    for field, suggestions in (("category", "known-categories"), ("tags", "known-tags")):
        assert re.search(rf'name="{field}"[^>]*list="{suggestions}"', page)
        editor = client.get(f"/transactions/{txn.id}/field/{field}/edit").text
        assert f'list="{suggestions}"' in editor
    assert "list=" not in client.get(f"/transactions/{txn.id}/field/comment/edit").text


@pytest.mark.integration
def test_icons_of_an_entry_stand_out_only_in_use(client: TestClient, storage: Storage) -> None:
    account = _seed_account(storage, "ICONS")
    txn = Txn(date="2024-01-01", amount_cents=100, to_account=account.id)
    txn = storage.txns.save(txn)

    def in_use() -> list[str]:
        pages = client.get(ALL_ENTRIES).text, client.get(f"/accounts/{account.code}").text
        found = [re.findall(r'class="btn btn--ghost in-use"\s+title="([^"]+)"', p) for p in pages]
        assert found[0] == found[1]
        return found[0]

    assert in_use() == []
    client.post(f"/transactions/{txn.id}/notes", data={"text": "Ask the bank"})
    assert in_use() == ["Notas"]
    storage.txns.save(txn.model_copy(update={"needs_resolution": True}))
    assert len(in_use()) == 2

    notes = client.get(f"/transactions/{txn.id}/notes").text
    assert notes.count('aria-label="Remover nota"') == 1
    assert "Remover movimento" not in notes


@pytest.mark.integration
def test_cells_open_with_enter(client: TestClient, storage: Storage) -> None:
    storage.txns.save(Txn(date="2024-01-01", amount_cents=100, comment="Lunch"))
    row = client.get(ALL_ENTRIES).text.split("<tr data-row>")[1].split("</tr>")[0]
    cells = re.findall(r"<td\s+class=\"editable-cell.*?>", row, re.DOTALL)
    assert len(cells) == 7
    for cell in cells:
        assert "keyup[key=='Enter'&&target==this]" in cell
        assert 'tabindex="0"' in cell
        assert "data-label=" in cell  # its name where the header is not shown


@pytest.mark.integration
def test_entries_created_by_an_agent_have_a_mark(client: TestClient, storage: Storage) -> None:
    account = _seed_account(storage, "CC")
    agent = create_agent(AgentCreate(name="Claude <Code>"), storage).agent
    data = TxnCreate(date="2026-01-15", from_account=account.id, amount_cents=5, comment="Theirs")
    maker = Maker(made_by=agent.client_id, agent_name=agent.name)
    assert isinstance(storage, InMemoryStorage)
    with recording(storage, maker) as recorded:
        create_txn(data, recorded)
    create_txn(data.model_copy(update={"comment": "Mine"}), storage)
    client.cookies.set("locale", "en")
    for url in (ALL_ENTRIES, "/accounts/CC"):
        rows = client.get(url).text.split("<tr")
        marked = [row for row in rows if "agent-mark" in row]
        assert len(marked) == 1
        assert "Theirs" in marked[0]
        assert "Created by Claude &lt;Code&gt;" in marked[0]


@pytest.mark.integration
def test_search_finds_a_word_in_a_note(client: TestClient, storage: Storage) -> None:
    account = _seed_account(storage, "CC")
    data = TxnCreate(date="2026-01-15", from_account=account.id, amount_cents=5, comment="Pipes")
    add_txn_note(create_txn(data, storage).id, "Ask the plumber", storage)
    create_txn(data.model_copy(update={"comment": "Cake"}), storage)
    page = client.get(ALL_ENTRIES + "&q=PLUMBER").text
    assert "Pipes" in page
    assert "Cake" not in page


def _groups(page: str) -> dict[str, tuple[int, list[str]]]:
    """The rows and the amounts (in, out, difference) of each group, by the name of its account."""
    found: dict[str, tuple[int, list[str]]] = {}
    for group in page.split('<details class="account-group">')[1:]:
        summary, table = group.split("</summary>")
        name = re.search(r'account-group__name">([^<]+)<', summary)
        assert name
        amounts = re.findall(r"num[^>]*>([^<]+)<", summary)
        found[name[1]] = (table.count("<tr>") - 1, amounts)
    return found


@pytest.mark.integration
def test_entries_grouped_by_account(client: TestClient, storage: Storage) -> None:
    a, b = _seed_account(storage, "A"), _seed_account(storage, "B")
    for day in range(1, 31):
        storage.txns.save(Txn(date=f"2026-01-{day:02d}", amount_cents=100, to_account=a.id))
    move = Txn(date="2026-01-31", amount_cents=1000, from_account=a.id, to_account=b.id)
    storage.txns.save(move.model_copy(update={"needs_resolution": True}))
    storage.txns.save(Txn(date="2026-02-01", amount_cents=700, from_account=b.id, comment="Later"))

    january = "/transactions?date_from=2026-01-01&date_to=2026-01-31&group=account"
    page = client.get(january).text
    assert _groups(page) == {
        "A": (31, [fmt_eur(3000), fmt_eur(1000), fmt_eur(2000)]),
        "B": (1, [fmt_eur(1000), fmt_eur(0), fmt_eur(1000)]),
    }
    assert "Later" not in page
    assert "data-new-row hidden" not in page.split('id="ledger"')[1].split("</form>")[-1]

    # The other filters apply, and the choice stays with them.
    page = client.get(f"{january}&account={b.id}").text
    assert set(_groups(page)) == {"B"}
    assert '<input type="hidden" name="group" value="account">' in page
    assert "group=account" in html.unescape(page.split('hx-trigger="entries-changed')[0])
    assert "Nenhum movimento encontrado." in client.get(f"{january}&q=zzz").text


@pytest.mark.integration
@pytest.mark.parametrize("group", ["", "&group=", "&group=other"])
def test_entries_are_in_a_list_unless_grouped(
    client: TestClient, storage: Storage, group: str
) -> None:
    storage.txns.save(Txn(date="2026-01-01", amount_cents=100, to_account=1, comment="Listed"))
    page = client.get(ALL_ENTRIES + group).text
    assert ">Listed</td>" in page
    assert not _groups(page)
