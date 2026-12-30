import html
import re

import pytest
from fastapi.testclient import TestClient

from patrimonio_core.models import Account, Setting, Txn
from patrimonio_core.money import fmt_eur
from patrimonio_core.periods import current_period, shift_period
from patrimonio_core.schemas import AccountCreate
from patrimonio_core.services.accounts import create_account
from patrimonio_core.storage import Storage

pytestmark = pytest.mark.integration

LAST_MONTH, MONTH_BEFORE = (shift_period(current_period(), -ago) for ago in (1, 2))


def _account(storage: Storage, account_type: str = "savings") -> Account:
    data = {"code": "SAV", "name": "Savings", "tier": "immediate", "opening_cents": 100_000}
    data |= {"account_type": account_type, "opening_date": "2024-01-01"}
    return create_account(AccountCreate.model_validate(data), storage)


def _entries(storage: Storage, account: Account, tags: str | None = None) -> None:
    for period, cents in ((MONTH_BEFORE, 10_000), (LAST_MONTH, 30_000)):
        storage.txns.save(
            Txn(date=f"{period}-10", from_account=account.id, amount_cents=cents, tags=tags)
        )


def _part(client: TestClient, locale: str = "en") -> str:
    client.cookies.set("locale", locale)
    return html.unescape(client.get("/partials/projection?months=12").text)


def _made_of(part: str) -> list[str]:
    return re.findall(r"<dd[^>]*>([^<]+)</dd>", part)


def test_the_range_and_what_the_change_is_made_of(client: TestClient, storage: Storage) -> None:
    _entries(storage, _account(storage))
    part = _part(client)
    # 600 € now, and 200 € less each month
    start, end, change = fmt_eur(60_000), fmt_eur(-180_000), fmt_eur(-240_000)
    assert _made_of(part) == [start, fmt_eur(0), change, fmt_eur(0), end]
    assert part.count('class="chart__bound"') == 2
    first = re.findall(r'data-value="([^"]+)"', part)[0]
    # Months of 100 € and 300 €: √(20 000 × (1 + 1/2)) = 173,21 €
    low, high = fmt_eur(40_000 - 17_321), fmt_eur(40_000 + 17_321)
    assert first == f"{fmt_eur(40_000)} (from {low} to {high})"


def test_the_help_has_the_figures_in_use(client: TestClient, storage: Storage) -> None:
    account = _account(storage)
    part = _part(client)
    assert 'data-modal-open="projection-help"' in part
    assert 'id="projection-help"' in part
    assert "There are no past months to average yet." in part
    _entries(storage, account)
    averages = f"From {MONTH_BEFORE} to {LAST_MONTH}: {fmt_eur(0)} in and {fmt_eur(20_000)} out"
    assert averages in _part(client)
    assert "Como a projeção é calculada" in _part(client, "pt-BR")


@pytest.mark.parametrize("locale", ["en", "pt-BR"])
def test_no_text_of_the_projection_is_missing(
    client: TestClient, storage: Storage, locale: str
) -> None:
    account = _account(storage)
    for months in (1, -2):  # one of the past, and one already recorded for later
        day = f"{shift_period(current_period(), -months)}-10"
        storage.txns.save(Txn(date=day, to_account=account.id, amount_cents=500))
    part = _part(client, locale)
    assert len(_made_of(part)) == 6
    assert not re.search(r"projection\.\w", part)


def test_the_tag_of_exceptional_entries_is_a_setting(client: TestClient, storage: Storage) -> None:
    _entries(storage, _account(storage), tags="one-off")
    assert "All of them count." in _part(client)
    options = "/settings/exceptional-tag/options"
    assert 'data-tag-option="one-off"' in client.get(f"{options}?exceptional_tag=one").text
    saved = client.post("/settings", data={"exceptional_tag": "ONE-OFF"}).text
    assert 'name="exceptional_tag"\n      value="one-off"' in saved
    part = _part(client)
    assert "Entries with the tag “one-off” are exceptional" in part
    assert _made_of(part)[-1] == fmt_eur(60_000)
    refused = client.post("/settings", data={"tag": "fixed", "exceptional_tag": "a, b"})
    assert refused.status_code == 422
    assert [s.key for s in storage.settings.all()] == ["exceptional_tag"]


def test_undoing_the_tag_updates_the_settings(client: TestClient, storage: Storage) -> None:
    storage.settings.save(Setting(key="exceptional_tag", value="before"))
    client.post("/settings", data={"exceptional_tag": "after"})
    undone = client.post(f"/settings/history/{storage.changes.all()[-1].id}/undo").text
    assert 'name="exceptional_tag"\n      value="before"' in undone


def test_the_expected_return_is_set_in_the_page_of_the_account(
    client: TestClient, storage: Storage
) -> None:
    url = f"/accounts/{_account(storage).id}/expected-return"
    assert 'value="0,00"' in client.get("/accounts/SAV").text.split('id="expected-return"')[1]
    assert 'value="3,50"' in client.post(url, data={"rate_str": "3,5"}).text
    assert 'value="3,50"' in client.get("/accounts/SAV").text
    returns = _made_of(_part(client))[3]
    assert returns == f"+{fmt_eur(3_551)}"  # 1 000 € at 3,5 % / 12, for 12 months

    for wrong in ("abc", "150", "-1"):
        refused = client.post(url, data={"rate_str": wrong})
        assert refused.headers["X-Rejected"] == "true"
        assert f'value="{wrong}"' in refused.text
        assert "between 0 and 100" in refused.text
    assert [y.annual_rate for y in storage.expected_yields.all()] == [0.035]

    assert 'value="0,00"' in client.post(url, data={"rate_str": ""}).text


def test_a_checking_account_has_no_expected_return(client: TestClient, storage: Storage) -> None:
    _account(storage, "checking")
    assert 'id="expected-return"' not in client.get("/accounts/SAV").text
