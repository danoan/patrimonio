"""Smoke tests for pages and partials that lack coverage."""

import html
import re

import pytest
from fastapi.testclient import TestClient

from patrimonio_core.models import Account, Payslip, Person, RecurringRule, Setting, Txn
from patrimonio_core.money import fmt_eur
from patrimonio_core.periods import current_period, period_bounds, shift_period
from patrimonio_core.schemas import AccountCreate, TxnCreate
from patrimonio_core.services.accounts import create_account
from patrimonio_core.services.ledger import create_txn
from patrimonio_core.storage import Storage


def _seed_account(storage: Storage, code: str, tier: str = "immediate") -> Account:
    return create_account(
        AccountCreate(code=code, name=code, tier=tier, opening_date="2024-01-01"),
        storage,
    )


@pytest.mark.integration
def test_overview_page(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "patrimônio" in response.text.lower()


@pytest.mark.integration
def test_overview_chart_placeholder_when_no_txns(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    history, _projection = response.text.split('id="projection"')
    assert "<svg" not in history
    assert "Histórico disponível após movimentos" in response.text


@pytest.mark.integration
def test_overview_chart_renders_with_multi_month_history(
    client: TestClient, storage: Storage
) -> None:
    acc = _seed_account(storage, "OV-CHART")
    create_txn(
        TxnCreate(date="2024-01-15", to_account=acc.id, amount_cents=10_000),
        storage,
    )
    response = client.get("/")
    assert response.status_code == 200
    history, _projection = response.text.split('id="projection"')
    assert "<svg" in history
    assert "2024-01" in history


@pytest.mark.integration
def test_overview_kpis_partial(client: TestClient) -> None:
    response = client.get("/partials/kpis")
    assert response.status_code == 200
    assert "immediate" in response.text


@pytest.mark.integration
def test_accounts_page(client: TestClient, storage: Storage) -> None:
    _seed_account(storage, "CONTAS-TEST")
    response = client.get("/accounts")
    assert response.status_code == 200
    assert "CONTAS-TEST" in response.text


def _account_tabs(page: str) -> dict[str, str]:
    """The content of each tab, by account type."""
    parts = page.split('<section data-panel="')[1:]
    return {part.split('"')[0]: part.split("</section>")[0] for part in parts}


@pytest.mark.integration
def test_accounts_are_in_the_tab_of_their_type(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "MOVES")
    page = client.get("/accounts").text
    assert page.count("data-tab=") == 3
    tabs = _account_tabs(page)
    assert list(tabs) == ["checking", "savings", "variable"]
    descriptions = [tab.split("<p ")[1].split("</p>")[0] for tab in tabs.values()]
    assert "fica fora do patrimônio" in descriptions[0]
    assert "Livret A" in descriptions[1]
    assert "Registre o valor a cada mês" in descriptions[2]
    assert [name for name, tab in tabs.items() if "MOVES" in tab] == [acc.account_type]

    url = f"/accounts/{acc.id}/field/account_type"
    tabs = _account_tabs(client.patch(url, data={"value": "variable"}).text)
    assert [name for name, tab in tabs.items() if "MOVES" in tab] == ["variable"]


@pytest.mark.integration
def test_an_account_is_added_in_the_last_row_of_its_tab(
    client: TestClient, storage: Storage
) -> None:
    savings = _account_tabs(client.get("/accounts").text)["savings"]
    last_row = savings.split("<tr data-new-row hidden>")[1]
    fields = set(re.findall(r'name="(\w+)"', last_row))
    assert 'name="account_type" value="savings"' in last_row
    data = {
        "code": "LIVRET",
        "name": "Livret A",
        "tier": "immediate",
        "account_type": "savings",
        "currency": "EUR",
        "opening_date": "2024-01-15",
        "opening_str": "1.234,56",
    }
    assert fields == set(data)
    tabs = _account_tabs(client.post("/accounts", data=data).text)
    assert "LIVRET" in tabs["savings"]
    assert "2024-01-15" in tabs["savings"]
    assert "LIVRET" not in tabs["checking"] + tabs["variable"]
    assert storage.accounts.all()[0].opening_cents == 123_456


@pytest.mark.integration
def test_account_detail_page(client: TestClient, storage: Storage) -> None:
    _seed_account(storage, "DETAIL-ACC")
    response = client.get("/accounts/DETAIL-ACC")
    assert response.status_code == 200
    assert "DETAIL-ACC" in response.text


@pytest.mark.integration
def test_account_detail_not_found(client: TestClient) -> None:
    response = client.get("/accounts/DOESNOTEXIST")
    assert response.status_code == 404


@pytest.mark.integration
def test_division_page(client: TestClient, storage: Storage) -> None:
    response = client.get("/division")
    assert response.status_code == 200


@pytest.mark.integration
def test_division_with_people(client: TestClient, storage: Storage) -> None:
    p = Person(
        name="Daniel",
        gross_cents=400000,
        net_before_taxes_cents=320000,
        net_taxable_cents=320000,
        net_taxable_avg_cents=320000,
        withholding_rate=0.2,
    )
    p = storage.people.save(p)
    response = client.get("/division")
    assert response.status_code == 200
    assert "Daniel" in response.text
    # The columns have the names, and the tooltips, of the table of people.
    names = r'<th class="num"( title="[^"]+")>([^<]+)</th>'
    household = re.findall(names, client.get("/settings").text.split('id="salaries"')[1])
    split = re.findall(names, response.text)
    assert len(split) == 4
    assert set(split) <= set(household)


@pytest.mark.integration
def test_division_date_range_params(client: TestClient) -> None:
    response = client.get("/division", params={"start": "2024-03-20", "end": "2024-04-05"})
    assert response.status_code == 200
    assert 'value="2024-03-20"' in response.text
    assert 'value="2024-04-05"' in response.text


@pytest.mark.integration
def test_division_by_month(client: TestClient, storage: Storage) -> None:
    storage.people.save(
        Person(
            name="Ana",
            gross_cents=1,
            net_before_taxes_cents=300_000,
            net_taxable_cents=0,
            net_taxable_avg_cents=0,
            withholding_rate=0,
        )
    )
    storage.settings.save(Setting(key="fixed_expense_tag", value="fixed"))
    acc = _seed_account(storage, "SPLIT")
    this_month = current_period()
    last_month, next_month = shift_period(this_month, -1), shift_period(this_month, 1)
    amounts = {this_month: 11_100, last_month: 22_200, next_month: 44_400}
    for period, cents in amounts.items():
        data = TxnCreate(date=f"{period}-15", from_account=acc.id, amount_cents=cents, tags="fixed")
        create_txn(data, storage)

    def chosen(page: str) -> list[str]:
        return re.findall(r'btn--small active"[^>]*>([^<]+)<', page)

    page = client.get("/division").text
    assert chosen(page) == ["Mês atual"]
    assert "111,00" in page
    assert "Limpar" not in page  # the split always has a period
    urls = re.findall(r'hx-get="(/division\?[^"]+)"', page)
    others = {urls[0]: ("Mês passado", "222,00"), urls[-1]: ("Próximo mês", "444,00")}
    assert len(urls) == 3
    for url, (name, fixed_costs) in others.items():
        page = client.get(html.unescape(url)).text
        assert chosen(page) == [name]
        assert fixed_costs in page
    dates = {"start": f"{last_month}-01", "end": f"{this_month}-28"}
    page = client.get("/division", params=dates).text
    assert chosen(page) == [f"Personalizado: {last_month}-01 &rarr; {this_month}-28"]
    assert "333,00" in page


@pytest.mark.integration
def test_division_invalid_dates_fall_back_to_month(client: TestClient) -> None:
    from patrimonio_core.services.division import month_range

    response = client.get("/division", params={"start": "garbage", "end": ""})
    assert response.status_code == 200
    assert f'value="{month_range()[0].isoformat()}"' in response.text


@pytest.mark.integration
def test_stocks_page(client: TestClient) -> None:
    response = client.get("/stocks")
    assert response.status_code == 200


@pytest.mark.integration
def test_stocks_are_divided_into_tabs(client: TestClient) -> None:
    page = client.get("/stocks").text
    panels = page.split("data-panel=")[1:]
    assert [panel.split('"')[1] for panel in panels] == ["eur", "usd"]
    for table_id, panel in (("positions", 0), ("trades", 0), ("usd-events", 1)):
        assert f'id="{table_id}"' in panels[panel]
        assert page.count(f'id="{table_id}"') == 1


@pytest.mark.integration
def test_the_former_usd_page_opens_its_tab(client: TestClient) -> None:
    response = client.get("/stocks-usd", follow_redirects=False)
    assert response.headers["location"] == "/stocks#usd"


@pytest.mark.integration
def test_config_page(client: TestClient) -> None:
    response = client.get("/settings")
    assert response.status_code == 200
    assert "PFU" in response.text


@pytest.mark.integration
def test_settings_are_divided_into_tabs(client: TestClient) -> None:
    page = client.get("/settings").text
    panels = page.split("data-panel=")[1:]
    assert [panel.split('"')[1] for panel in panels] == [
        "taxes",
        "split",
        "projection",
        "taxes",
        "categories",
        "household",
        "agents",
        "history",
    ]
    contents = (
        'name="pfu"',
        'name="tag"',
        'name="exceptional_tag"',
        'id="tax-brackets"',
        'id="category-groups"',
        'id="salaries"',
        'id="agents"',
        'id="history"',
    )
    for panel, content in zip(panels, contents, strict=True):
        assert content in panel
    for name in ("Impostos", "Divisão", "Família"):
        assert f">{name}</button>" in page


@pytest.mark.integration
def test_pages_that_need_people_link_to_their_tab(client: TestClient) -> None:
    for page in ("/division", "/income-tax"):
        assert 'href="/settings#household"' in client.get(page).text


@pytest.mark.integration
def test_create_person_via_config(client: TestClient) -> None:
    response = client.post(
        "/settings/people",
        data={
            "name": "Sofia",
            "gross_str": "3000.00",
            "net_before_taxes_str": "2400.00",
            "net_taxable_str": "2400.00",
            "net_taxable_avg_str": "2400.00",
            "withholding_str": "16,67",
        },
    )
    assert response.status_code == 200
    assert "Sofia" in response.text


@pytest.mark.integration
@pytest.mark.parametrize(
    ("page", "table_id", "button", "form", "names"),
    [
        (
            "/settings",
            "salaries",
            "Adicionar pessoa",
            "new-person",
            "name gross_str net_before_taxes_str net_taxable_str net_taxable_avg_str"
            " withholding_str",
        ),
        (
            "/stocks",
            "trades",
            "Adicionar operação",
            "new-trade",
            "date kind ticker qty price_str order_cost_str",
        ),
        (
            "/stocks",
            "usd-events",
            "Adicionar evento",
            "new-event",
            "date kind ticker qty gross_str net_str fx_str",
        ),
    ],
)
def test_entries_are_added_in_the_last_row_of_the_table(
    client: TestClient, page: str, table_id: str, button: str, form: str, names: str
) -> None:
    table = client.get(page).text.split(f'id="{table_id}"')[1].split("</table>")[0]
    head = table.split("</thead>")[0]
    rows, new_row = table.split("<tr data-new-row hidden>")
    assert f"{button}</button>" in rows.split("<tr>")[-1]
    assert new_row.count("<td>") == head.count("<th>") + head.count("<th ")
    for icon, label in (("&check;", "Salvar"), ("&times;", "Cancelar")):
        assert re.search(rf'aria-label="{label}"[^>]*>{icon}</button>', new_row)
    assert re.findall(rf'form="{form}"[^>]* name="(\w+)"', new_row) == names.split()


@pytest.mark.integration
def test_both_tables_of_stocks_start_with_the_same_columns(client: TestClient) -> None:
    page = client.get("/stocks").text
    trades, events = (
        re.findall(r"<th[^>]*>([^<]+)</th>", page.split(f'id="{table_id}"')[1].split("</thead>")[0])
        for table_id in ("trades", "usd-events")
    )
    assert trades == [
        "Data",
        "Tipo",
        "Ticker",
        "Qtd.",
        "Preço",
        "Bruto",
        "Custos / Retenção",
        "Líquido",
        "Realizado",
    ]
    assert events == [*trades, "Taxa", "Líquido (EUR)"]


@pytest.mark.integration
def test_rename_account_via_accounts(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "RENAME-ACC")
    response = client.patch(
        f"/accounts/{acc.id}/field/name",
        data={"value": "Renamed Account"},
    )
    assert response.status_code == 200
    assert "Renamed Account" in response.text


@pytest.mark.integration
def test_delete_transaction_from_statement(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "DEL-EXT")
    txn = create_txn(
        TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=1000, comment="Remove-me"),
        storage,
    )
    response = client.request("DELETE", f"/accounts/{acc.id}/transactions/{txn.id}")
    assert response.status_code == 200
    assert "Remove-me" not in response.text
    assert 'hx-swap-oob="true"' in response.text

    detail = client.get(f"/accounts/{acc.code}")
    assert "Remove-me" not in detail.text


def _saved_tag(storage: Storage) -> str | None:
    setting = storage.settings.get("fixed_expense_tag")
    return setting.value if setting else None


def _seed_tags(storage: Storage, tags: str) -> None:
    storage.recurring_rules.save(
        RecurringRule(kind="fixed", description="Rent", amount_cents=1000, tags=tags)
    )


@pytest.mark.integration
def test_one_button_saves_all_settings(client: TestClient) -> None:
    page = client.get("/settings").text
    assert re.findall(r'<button type="submit" form="settings-form"[^>]*disabled>', page)
    assert 'type="submit"' not in page.split('id="settings-form"')[1].split("</form>")[0]

    saved = client.post("/settings", data={"pfu": "0.28", "tag": "home"}).text
    for text in (saved, client.get("/settings").text):
        assert 'value="0.28"' in text
        assert 'value="home"' in text


@pytest.mark.integration
def test_settings_that_are_not_sent_stay_the_same(client: TestClient, storage: Storage) -> None:
    client.post("/settings", data={"pfu": "0.28", "tag": "home"})
    client.post("/settings", data={"tag": "other"})
    client.post("/settings", data={"pfu": "0.29"})
    assert _saved_tag(storage) == "other"
    client.post("/settings", data={"tag": ""})
    assert _saved_tag(storage) == ""
    assert 'value="0.29"' in client.get("/settings").text


@pytest.mark.integration
@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"pfu": "7", "tag": "home"}, "A taxa PFU deve ser um número entre 0 e 1."),
        ({"pfu": "", "tag": "home"}, "A taxa PFU deve ser um número entre 0 e 1."),
        ({"pfu": "0.28", "tag": "home, fixed"}, "Uma tag não pode conter vírgula."),
    ],
)
def test_nothing_is_saved_if_one_setting_is_refused(
    client: TestClient, storage: Storage, changes: dict[str, str], message: str
) -> None:
    response = client.post("/settings", data=changes)
    assert (response.status_code, response.text) == (422, message)
    assert storage.settings.all() == []


@pytest.mark.integration
@pytest.mark.parametrize(
    ("typed", "saved"),
    [("new one", "new one"), (" home ", "home"), ("HOME", "home"), ("hom", "hom"), ("", "")],
)
def test_saving_the_fixed_expense_tag(
    client: TestClient, storage: Storage, typed: str, saved: str
) -> None:
    _seed_tags(storage, "home,other")
    client.post("/settings", data={"tag": typed})
    assert _saved_tag(storage) == saved


@pytest.mark.integration
def test_tag_suggestions(client: TestClient, storage: Storage) -> None:
    _seed_tags(storage, "casa, fixo, pão")

    def suggested(typed: str) -> list[str]:
        response = client.get("/settings/fixed-expense-tag/options", params={"tag": typed})
        return re.findall(r'data-tag-option="(.*?)"', response.text)

    assert suggested("") == ["casa", "fixo", "pão"]
    assert suggested("cas") == ["casa", "cas"]  # the last one creates it
    assert suggested("CASA") == ["casa"]
    assert suggested("viagem") == ["viagem"]
    assert suggested("casa, fixo") == []
    client.post("/settings", data={"tag": "casa"})
    assert suggested("casa") == ["casa", "fixo", "pão"]


@pytest.mark.integration
def test_the_columns_of_people_are_explained(client: TestClient) -> None:
    client.cookies.set("locale", "en")
    head = client.get("/settings").text.split('id="salaries"')[1].split("</thead>")[0]
    assert re.findall(r'<th class="num" title="[^"]{20,}">([^<]+)</th>', head) == [
        "Gross Salary",
        "Net before PAS",
        "Net Taxable",
        "Net Taxable (12-Mo Avg)",
        "PAS",
        "Net Salary",
    ]


@pytest.mark.integration
def test_browsers_check_if_the_styles_have_changed(client: TestClient) -> None:
    first = client.get("/static/css/tokens.css")
    assert first.headers["Cache-Control"] == "no-cache"
    again = client.get("/static/css/tokens.css", headers={"If-None-Match": first.headers["ETag"]})
    assert again.status_code == 304


@pytest.mark.integration
def test_personal_money_by_month(client: TestClient, storage: Storage) -> None:
    storage.settings.save(Setting(key="fixed_expense_tag", value="fixed"))
    months = [shift_period(current_period(), -ago) for ago in (3, 2, 1)]
    for name in ("Ana", "Bea"):
        amounts = {"gross_cents": 1, "net_before_taxes_cents": 100_000, "net_taxable_cents": 0}
        person = storage.people.save(
            Person.model_validate(
                {"name": name, "net_taxable_avg_cents": 0, "withholding_rate": 0, **amounts}
            )
        )
        if name == "Ana":
            for month in months[1:]:
                data = {"person_id": person.id, "period": month, "withholding_rate": 0, **amounts}
                storage.payslips.save(Payslip.model_validate(data))

    assert 'id="personal-money"' not in client.get("/division").text
    for month in months:
        storage.txns.save(Txn(date=f"{month}-05", amount_cents=50_000, tags="fixed"))
    ana, bea = client.get("/division").text.split('id="personal-money"')[1].split("chart-wrap")[1:]
    values = r'data-period="([^"]+)" data-value="([^"]+)"'
    each = fmt_eur(75_000)
    assert re.findall(values, ana) == [
        (f"{months[0]} (estimativa)", each),
        (months[1], each),
        (months[2], each),
    ]
    assert re.findall(values, bea) == [(f"{month} (estimativa)", each) for month in months]

    # The scale starts at zero, so these are at the top of it.
    assert set(re.findall(r'data-y="([^"]+)"', ana + bea)) == {"7.5"}

    first, last = (day.isoformat() for day in period_bounds(months[2]))
    page = client.get("/division", params={"start": first, "end": last}).text
    assert "Renda estimada: Bea." in page
    assert "sendo pessoal (estimativa)" in client.get(f"/?month={months[2]}").text
