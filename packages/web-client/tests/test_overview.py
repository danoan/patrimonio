import html
import re

import pytest
from fastapi.testclient import TestClient

from patrimonio_core.models import Account, Txn
from patrimonio_core.money import fmt_eur
from patrimonio_core.periods import current_period, shift_period
from patrimonio_core.schemas import AccountCreate, FixedExpenseTagInput, RecurringRuleCreate
from patrimonio_core.services import household, recurring
from patrimonio_core.services.accounts import create_account
from patrimonio_core.storage import Storage
from patrimonio_web_client.dates import valid_month

pytestmark = pytest.mark.integration

THIS_MONTH = current_period()


def _account(storage: Storage, code: str = "CC", currency: str = "EUR") -> Account:
    data = {"code": code, "name": code, "tier": "immediate", "opening_date": "2024-01-01"}
    return create_account(AccountCreate.model_validate(data | {"currency": currency}), storage)


def _use_tag(storage: Storage) -> None:
    household.set_fixed_expense_tag(FixedExpenseTagInput(tag="shared"), storage)


def _spend(
    storage: Storage,
    account: Account | None,
    cents: int,
    category: str | None,
    tags: str | None = "shared",
    month: str = THIS_MONTH,
) -> None:
    storage.txns.save(
        Txn(
            date=f"{month}-01",
            from_account=account.id if account else None,
            amount_cents=cents,
            category=category,
            tags=tags,
        )
    )


def _rows(page: str) -> list[tuple[str, str, str]]:
    part = page[page.index('id="expenses"') :].split("</section>")[0]
    cells = re.findall(r'class="bars__(?:name|amount|share)">([^<]*)<', part)
    texts = [html.unescape(cell).replace("\u202f", " ").replace("\xa0", " ") for cell in cells]
    return list(zip(texts[::3], texts[1::3], texts[2::3], strict=True))


def test_expenses_by_category(client: TestClient, storage: Storage) -> None:
    _use_tag(storage)
    account = _account(storage)
    _spend(storage, account, 10_000, "Food")
    _spend(storage, account, 30_000, "Home & garden")
    _spend(storage, account, 5_000, "Food", tags=None)
    page = client.get("/").text
    assert _rows(page) == [("Home & garden", "300,00 €", "75 %"), ("Food", "100,00 €", "25 %")]
    assert f"<strong>{fmt_eur(40_000)}</strong>" in page
    [link] = re.findall(r'href="(/transactions\?[^"]*category=Home[^"]*)"', page)
    entries = client.get(html.unescape(link)).text
    assert "300,00" in entries
    assert "100,00" not in entries


def test_expenses_of_another_month(client: TestClient, storage: Storage) -> None:
    _use_tag(storage)
    last = shift_period(THIS_MONTH, -1)
    _spend(storage, _account(storage), 700, "Food", month=last)
    assert _rows(client.get("/").text) == []
    assert "Nenhuma despesa neste mês." in client.get("/").text
    part = client.get(f"/partials/expenses?month={last}").text
    assert part.startswith('<section id="expenses"')
    assert _rows(part) == [("Food", "7,00 €", "100 %")] == _rows(client.get(f"/?month={last}").text)
    assert f"month={shift_period(last, -1)}" in part
    assert f"month={THIS_MONTH}" in part


def test_expenses_without_a_category_an_account_or_in_dollars(
    client: TestClient, storage: Storage
) -> None:
    _use_tag(storage)
    _spend(storage, None, 1_800, None)
    _spend(storage, _account(storage, "USD", "USD"), 2_500, "Food")
    page = client.get("/")
    assert page.status_code == 200
    assert _rows(page.text) == [("Sem categoria", "18,00 €", "100 %"), ("Food", "$25.00", "100 %")]


def test_expenses_not_posted_yet(client: TestClient, storage: Storage) -> None:
    _use_tag(storage)
    account = _account(storage)
    for tags in ("shared, home", None):
        rule = {"kind": "fixed", "description": "Rent", "from_account": account.id}
        rule |= {"amount_cents": 5, "start_period": THIS_MONTH, "tags": tags}
        recurring.create_rule(RecurringRuleCreate.model_validate(rule), storage)
    assert "Fora do total: 1 despesa(s)" in client.get("/").text


def test_without_a_tag_for_expenses(client: TestClient) -> None:
    page = client.get("/").text
    assert "Nenhuma tag marca as despesas" in page
    assert 'href="/settings#split"' in page


def test_both_charts_have_the_values_of_all_their_points(
    client: TestClient, storage: Storage
) -> None:
    _account(storage)
    past, projection = client.get("/").text.split('id="projection"')
    assert f'data-period="{THIS_MONTH}" data-value="{fmt_eur(0)}"' in past
    assert past.count('class="chart__point"') > 12
    assert projection.count('class="chart__point"') == 24


def test_the_overview_has_no_tables(client: TestClient, storage: Storage) -> None:
    _account(storage)
    assert "<table" not in client.get("/").text


@pytest.mark.parametrize("raw", [None, "", "2026", "2026-13", "x-y", "0000-01"])
def test_what_is_not_a_month_is_the_current_one(raw: str | None) -> None:
    assert valid_month(raw) == THIS_MONTH


def test_a_month() -> None:
    assert valid_month("2026-2") == "2026-02"
