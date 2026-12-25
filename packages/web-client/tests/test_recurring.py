import re

import pytest
from fastapi.testclient import TestClient

from patrimonio_core.models import Account, Setting
from patrimonio_core.periods import current_period, shift_period
from patrimonio_core.services.recurring import pending_for_period, require_rule
from patrimonio_core.storage import Storage


def _seed_account(storage: Storage, code: str) -> Account:
    a = Account(code=code, name=code, tier="immediate", opening_cents=0, opening_date="2024-01-01")
    return storage.accounts.save(a)


def _all_pending(client: TestClient, period: str) -> dict[str, object]:
    """What the posting dialog sends when nothing was changed in it."""
    dialog = client.get(f"/recurring/apply/modal?period={period}").text
    ids = re.findall(r'name="listed" value="(\d+)"', dialog)
    amounts = re.findall(r'name="amount_str" value="([^"]+)"', dialog)
    return {"period": period, "listed": ids, "rule": ids, "amount_str": amounts}


@pytest.mark.integration
def test_get_recurring_page(client: TestClient) -> None:
    response = client.get("/recurring")
    assert response.status_code == 200
    assert "Recorrentes" in response.text


@pytest.mark.integration
def test_create_recurring_rule(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "R1")
    response = client.post(
        "/recurring",
        data={
            "kind": "fixed",
            "description": "Income",
            "to_account": str(acc.id),
            "amount_str": "800.00",
            "day_of_month": "1",
        },
    )
    assert response.status_code == 200
    assert "Income" in response.text


@pytest.mark.integration
def test_post_pending_rule(client: TestClient, storage: Storage) -> None:
    from patrimonio_core.schemas import RecurringRuleCreate
    from patrimonio_core.services.recurring import create_rule, pending_for_period

    acc = _seed_account(storage, "R2")
    rule = create_rule(
        RecurringRuleCreate(
            kind="fixed",
            description="Insurance",
            to_account=acc.id,
            amount_cents=5000,
        ),
        storage,
    )

    period = "2024-06"
    assert any(r.id == rule.id for r in pending_for_period(period, storage))

    response = client.post(
        f"/recurring/{rule.id}/post",
        data={"period": period},
    )
    assert response.status_code == 200
    # Should no longer be pending
    assert not any(r.id == rule.id for r in pending_for_period(period, storage))


@pytest.mark.integration
def test_post_all_pending_rules(client: TestClient, storage: Storage) -> None:
    from patrimonio_core.schemas import RecurringRuleCreate
    from patrimonio_core.services.recurring import create_rule, pending_for_period

    acc = _seed_account(storage, "R3")
    rule1 = create_rule(
        RecurringRuleCreate(
            kind="fixed", description="Rent", to_account=acc.id, amount_cents=50000
        ),
        storage,
    )
    rule2 = create_rule(
        RecurringRuleCreate(
            kind="fixed", description="Internet", to_account=acc.id, amount_cents=3000
        ),
        storage,
    )

    period = "2024-06"
    response = client.post("/recurring/post-pending", data=_all_pending(client, period))
    assert response.status_code == 200
    assert "Rent" in response.text
    assert not any(r.id in {rule1.id, rule2.id} for r in pending_for_period(period, storage))


@pytest.mark.integration
def test_recurring_page_has_new_rule_button(client: TestClient) -> None:
    response = client.get("/recurring")
    assert response.status_code == 200
    assert 'data-modal-open="new-rule-modal"' in response.text


@pytest.mark.integration
def test_recurring_page_renders_category_chips(client: TestClient, storage: Storage) -> None:
    from patrimonio_core.schemas import RecurringRuleCreate
    from patrimonio_core.services.recurring import create_rule

    acc = _seed_account(storage, "R9")
    create_rule(
        RecurringRuleCreate(
            kind="fixed",
            description="Rent",
            to_account=acc.id,
            amount_cents=1000,
            category="Fixed expense",
        ),
        storage,
    )
    response = client.get("/recurring")
    assert response.status_code == 200
    assert "data-category-filter-bar" in response.text
    assert 'data-category-chip="Fixed expense"' in response.text


@pytest.mark.integration
def test_recurring_page_no_chips_without_categories(client: TestClient) -> None:
    response = client.get("/recurring")
    assert response.status_code == 200
    assert "data-category-filter-bar" not in response.text


@pytest.mark.integration
def test_recurring_rows_carry_data_category(client: TestClient, storage: Storage) -> None:
    from patrimonio_core.schemas import RecurringRuleCreate
    from patrimonio_core.services.recurring import create_rule

    acc = _seed_account(storage, "R10")
    create_rule(
        RecurringRuleCreate(
            kind="fixed",
            description="Internet",
            to_account=acc.id,
            amount_cents=1000,
            category="Fixed expense",
        ),
        storage,
    )
    response = client.get("/recurring")
    assert response.status_code == 200
    assert 'data-category="Fixed expense"' in response.text


@pytest.mark.integration
def test_create_rule_with_past_start_backfills_txns(client: TestClient, storage: Storage) -> None:
    from datetime import date

    from patrimonio_core.services.balances import balance

    acc = _seed_account(storage, "R5")
    today = date.today()
    total = today.year * 12 + (today.month - 1) - 2
    start_period = f"{total // 12}-{total % 12 + 1:02d}"

    response = client.post(
        "/recurring",
        data={
            "kind": "fixed",
            "description": "Backdated deposit",
            "to_account": str(acc.id),
            "amount_str": "100,00",
            "day_of_month": "5",
            "start_period": start_period,
        },
    )
    assert response.status_code == 200
    # Two past months should have been auto-posted as real txns.
    assert balance(acc.id, storage) == 20000


@pytest.mark.integration
def test_finished_rule_appears_under_terminados(client: TestClient, storage: Storage) -> None:
    from patrimonio_core.periods import current_period, shift_period
    from patrimonio_core.schemas import RecurringRuleCreate
    from patrimonio_core.services.recurring import create_rule

    acc = _seed_account(storage, "R6")
    this_period = current_period()
    rule = create_rule(
        RecurringRuleCreate(
            kind="fixed",
            description="Finished Rule",
            to_account=acc.id,
            amount_cents=1000,
            start_period=shift_period(this_period, -3),
            end_period=shift_period(this_period, -1),
        ),
        storage,
    )
    create_rule(
        RecurringRuleCreate(
            kind="fixed", description="Active Rule", to_account=acc.id, amount_cents=1000
        ),
        storage,
    )
    response = client.get("/recurring")
    assert response.status_code == 200
    assert rule.id is not None
    active, finished = response.text.split('id="active-fixed"')[1].split('id="finished-fixed"')
    assert "Active Rule" in active
    assert "Finished Rule" not in active
    assert "Finished Rule" in finished
    assert "Active Rule" not in finished.split("<dialog")[0]


@pytest.mark.integration
def test_delete_rule_keeps_txns(client: TestClient, storage: Storage) -> None:
    from patrimonio_core.schemas import RecurringRuleCreate
    from patrimonio_core.services.balances import balance
    from patrimonio_core.services.recurring import create_rule, post_rule

    acc = _seed_account(storage, "R7")
    rule = create_rule(
        RecurringRuleCreate(
            kind="fixed",
            description="To remove",
            to_account=acc.id,
            amount_cents=2000,
        ),
        storage,
    )
    post_rule(rule.id, "2024-01", storage)

    response = client.request("DELETE", f"/recurring/{rule.id}")
    assert response.status_code == 200
    assert "To remove" not in response.text
    assert balance(acc.id, storage) == 2000


@pytest.mark.integration
def test_delete_rule_with_delete_txns_removes_txns(client: TestClient, storage: Storage) -> None:
    from patrimonio_core.schemas import RecurringRuleCreate
    from patrimonio_core.services.balances import balance
    from patrimonio_core.services.recurring import create_rule, post_rule

    acc = _seed_account(storage, "R8")
    rule = create_rule(
        RecurringRuleCreate(
            kind="fixed",
            description="To remove with transactions",
            to_account=acc.id,
            amount_cents=2000,
        ),
        storage,
    )
    post_rule(rule.id, "2024-01", storage)

    response = client.request("DELETE", f"/recurring/{rule.id}", params={"delete_txns": "true"})
    assert response.status_code == 200
    assert balance(acc.id, storage) == 0


@pytest.mark.integration
def test_skip_rule(client: TestClient, storage: Storage) -> None:
    from patrimonio_core.schemas import RecurringRuleCreate
    from patrimonio_core.services.recurring import create_rule, pending_for_period

    acc = _seed_account(storage, "R3")
    rule = create_rule(
        RecurringRuleCreate(
            kind="fixed",
            description="Gym",
            to_account=acc.id,
            amount_cents=3000,
        ),
        storage,
    )

    period = "2024-07"
    response = client.post(
        f"/recurring/{rule.id}/skip",
        data={"period": period},
    )
    assert response.status_code == 200
    assert not any(r.id == rule.id for r in pending_for_period(period, storage))
    # Still pending next month
    assert any(r.id == rule.id for r in pending_for_period("2024-08", storage))


@pytest.mark.integration
def test_recurring_page_has_tab_bar(client: TestClient) -> None:
    response = client.get("/recurring")
    assert response.status_code == 200
    assert "data-tab-group" in response.text
    assert 'data-tab="list"' in response.text
    assert 'data-tab="by-account"' in response.text


@pytest.mark.integration
def test_recurring_page_shows_grouped_by_account(client: TestClient, storage: Storage) -> None:
    from patrimonio_core.schemas import RecurringRuleCreate
    from patrimonio_core.services.recurring import create_rule

    acc = _seed_account(storage, "R11")
    create_rule(
        RecurringRuleCreate(
            kind="fixed",
            description="Savings",
            to_account=acc.id,
            amount_cents=15000,
        ),
        storage,
    )
    create_rule(
        RecurringRuleCreate(
            kind="fixed",
            description="Extra savings",
            to_account=acc.id,
            amount_cents=5000,
        ),
        storage,
    )

    response = client.get("/recurring")
    assert response.status_code == 200
    assert 'data-panel="by-account"' in response.text
    assert "R11" in response.text
    assert "200,00" in response.text  # 15000 + 5000 cents summed
    assert "2 regra(s)" in response.text


@pytest.mark.integration
def test_create_recurring_rule_with_notes(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "R12")
    response = client.post(
        "/recurring",
        data={
            "kind": "fixed",
            "description": "Car insurance",
            "to_account": str(acc.id),
            "amount_str": "50.00",
            "day_of_month": "1",
            "notes": "Renew in January",
        },
    )
    assert response.status_code == 200

    rule = next(
        (x for x in storage.recurring_rules.all() if x.description == "Car insurance"), None
    )
    assert rule is not None
    assert rule.notes == "Renew in January"


@pytest.mark.integration
def test_create_recurring_rule_with_tags(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "R12B")
    response = client.post(
        "/recurring",
        data={
            "kind": "fixed",
            "description": "Home insurance",
            "to_account": str(acc.id),
            "amount_str": "50.00",
            "day_of_month": "1",
            "tags": "home, insurance",
        },
    )
    assert response.status_code == 200

    rule = next(
        (x for x in storage.recurring_rules.all() if x.description == "Home insurance"), None
    )
    assert rule is not None
    assert rule.tags == "home, insurance"


@pytest.mark.integration
def test_config_modal_edit_and_save(client: TestClient, storage: Storage) -> None:
    from patrimonio_core.schemas import RecurringRuleCreate
    from patrimonio_core.services.recurring import create_rule

    acc = _seed_account(storage, "R13")
    rule = create_rule(
        RecurringRuleCreate(
            kind="fixed",
            description="Internet",
            to_account=acc.id,
            amount_cents=3000,
        ),
        storage,
    )

    edit_response = client.get(f"/recurring/{rule.id}/config/edit")
    assert edit_response.status_code == 200
    assert 'id="config-modal"' in edit_response.text
    assert "Internet" in edit_response.text

    save_response = client.post(
        f"/recurring/{rule.id}/config",
        data={"day_of_month": "12", "notes": "500Mb plan", "tags": "home, internet"},
    )
    assert save_response.status_code == 200
    assert "⚙️" in save_response.text

    rule = require_rule(rule.id, storage)
    assert rule.day_of_month == 12
    assert rule.notes == "500Mb plan"
    assert rule.tags == "home, internet"


@pytest.mark.integration
def test_config_modal_edit_missing_rule_404(client: TestClient) -> None:
    response = client.get("/recurring/9999/config/edit")
    assert response.status_code == 404


@pytest.mark.integration
def test_posting_dialog_lists_the_pending_rules_of_a_month(
    client: TestClient, storage: Storage
) -> None:
    acc = _seed_account(storage, "POST")
    rule = {"kind": "fixed", "amount_str": "80"}
    client.post("/recurring", data=rule | {"description": "Salary", "to_account": acc.id})
    late = {"description": "Rent", "from_account": acc.id, "day_of_month": "20"}
    client.post("/recurring", data=rule | late)
    this_period, following = current_period(), shift_period(current_period(), 1)

    dialog = client.get("/recurring/apply/modal").text
    assert re.findall(r">(\d{4}-\d\d) \((\d+)\)<", dialog)[0] == (this_period, "2")
    assert dialog.index("Salary") < dialog.index("Rent")  # by day
    assert re.findall(r'data-flow="(\w+)"', dialog) == ["in", "out"]
    assert dialog.count('value="80,00"') == 2

    client.post("/recurring/post-pending", data=_all_pending(client, this_period))
    dialog = client.get("/recurring/apply/modal").text  # nothing left this month: the next one
    assert f'name="period" value="{following}"' in dialog
    dialog = client.get(f"/recurring/apply/modal?period={this_period}").text
    assert f"Nada pendente em {this_period}." in dialog
    assert 'type="submit"' not in dialog


@pytest.mark.integration
def test_posting_the_ticked_rules_with_their_amounts(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "TICK")
    for name in ("Rent", "Electricity", "Gym"):
        rule = {"kind": "fixed", "description": name, "from_account": acc.id, "amount_str": "10"}
        client.post("/recurring", data=rule)
    ids = {rule.description: rule.id for rule in storage.recurring_rules.all()}
    form: dict[str, object] = {
        "period": current_period(),
        "listed": [ids["Rent"], ids["Electricity"], ids["Gym"]],
        "amount_str": ["10,00", "95,5", "not read, as it is not ticked"],
        "rule": [ids["Rent"], ids["Electricity"]],
    }
    refused = client.post("/recurring/post-pending", data=form | {"rule": [ids["Gym"]]})
    assert refused.status_code == 422
    page = client.post("/recurring/post-pending", data=form)
    assert "1 regra(s) pendente(s)" in page.text
    assert page.headers["HX-Trigger"] == "entries-changed"
    posted = {txn.comment: txn.amount_cents for txn in storage.txns.all()}
    assert posted == {"Rent": 10_00, "Electricity": 95_50}


@pytest.mark.integration
def test_apply_next_month_posts_only_that_month(client: TestClient, storage: Storage) -> None:
    from patrimonio_core.periods import current_period, next_period
    from patrimonio_core.schemas import RecurringRuleCreate
    from patrimonio_core.services.recurring import create_rule

    acc = _seed_account(storage, "AHEAD")
    rule = create_rule(
        RecurringRuleCreate(
            kind="fixed",
            description="Income in advance",
            to_account=acc.id,
            amount_cents=80000,
            day_of_month=5,
        ),
        storage,
    )
    upcoming = next_period(current_period())

    response = client.post("/recurring/post-pending", data=_all_pending(client, upcoming))
    assert response.status_code == 200
    txn = next(x for x in storage.txns.all() if x.recurring_id == rule.id)
    assert txn.date.startswith(upcoming)


@pytest.mark.integration
def test_the_former_recurring_page_opens_the_tab(client: TestClient) -> None:
    response = client.get("/recurring", follow_redirects=False)
    assert response.headers["location"] == "/transactions#recurring"


@pytest.mark.integration
def test_applying_rules_updates_the_notice_and_the_entries(
    client: TestClient, storage: Storage
) -> None:

    acc = _seed_account(storage, "NOTICE")
    rule = {"kind": "fixed", "description": "Rent", "to_account": acc.id, "amount_str": "10"}
    created = client.post("/recurring", data=rule)
    assert "1 regra(s) pendente(s)" in created.text
    assert "HX-Trigger" not in created.headers

    page = client.get("/transactions").text
    notice, tabs = page.split('data-tab="entries"')
    assert "1 regra(s) pendente(s)" in notice
    assert tabs.count('id="pending-banner"') == 0
    assert 'hx-trigger="entries-changed from:body"' in tabs

    applied = client.post("/recurring/post-pending", data=_all_pending(client, current_period()))
    assert 'id="pending-banner" hx-swap-oob="true"></div>' in applied.text
    assert applied.headers["HX-Trigger"] == "entries-changed"


def _tables(page: str) -> dict[str, str]:
    """The tables of rules, by status and kind."""
    parts = re.split(r'<div id="((?:active|finished)-\w+)"', page.split('id="recurring-list"')[1])
    return dict(zip(parts[1::2], parts[2::2], strict=True))


@pytest.mark.integration
def test_rules_are_divided_by_status_and_kind(client: TestClient, storage: Storage) -> None:
    empty = _tables(client.get("/transactions").text)
    assert list(empty) == [
        "active-fixed",
        "active-installment",
        "finished-fixed",
        "finished-installment",
    ]
    assert all("Nenhuma regra aqui." in table for table in empty.values())
    acc = _seed_account(storage, "ONE")
    rule = {"kind": "installment", "description": "TV", "from_account": acc.id}
    rule |= {"amount_str": "10", "installments": "3"}
    tables = _tables(client.post("/recurring", data=rule).text)
    assert [name for name, table in tables.items() if "<table>" in table] == ["active-installment"]
    assert "Mostrar mais ({count})" in tables["active-installment"]


@pytest.mark.integration
def test_each_kind_has_the_columns_it_needs(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "COLS")
    rule = {"description": "X", "from_account": acc.id, "amount_str": "10", "installments": "3"}
    rule |= {"start_period": "2099-01"}
    client.post("/recurring", data=rule | {"kind": "installment"})
    fixed_rule = rule | {"kind": "fixed", "installments": "", "end_period": "2099-08"}
    tables = _tables(client.post("/recurring", data=fixed_rule).text)
    fixed, installment = (
        tables[name].split("</table>")[0] for name in ("active-fixed", "active-installment")
    )

    first = ["Descrição", "Categoria", "De", "Para", "Valor"]
    assert re.findall(r"<th(?: [^>]*)?>([^<]*)", fixed) == [*first, "Início", "Estado", ""]
    assert re.findall(r"<th(?: [^>]*)?>([^<]*)", installment) == [
        *first,
        "Dia",
        "Período",
        "Progresso",
        "Estado",
        "",
    ]
    assert ">2099-01</td>" in fixed
    assert 'title="2099-01 → 2099-08"' in fixed
    for table in (fixed, installment):  # every row is as wide as the header
        row = table.split("<tr data-row")[1].split("</tr>")[0]
        columns = table.count("<th>") + table.count("<th ")
        assert row.count("<td") == columns
        assert f'colspan="{columns}"' in table


@pytest.mark.integration
def test_pending_rules_come_first(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "ORDER")
    for name in ("First", "Second"):
        rule = {"kind": "fixed", "description": name, "to_account": acc.id, "amount_str": "10"}
        page = client.post("/recurring", data=rule).text
    first, second = storage.recurring_rules.all()
    assert page.index("First") < page.index("Second")
    page = client.post(f"/recurring/{first.id}/post", data={"period": current_period()}).text
    table = _tables(page)["active-fixed"]
    assert table.index("Second") < table.index("First")
    assert second.id in {r.id for r in pending_for_period(current_period(), storage)}


@pytest.mark.integration
def test_each_sub_tab_has_the_categories_of_its_rules(client: TestClient, storage: Storage) -> None:
    from patrimonio_core.schemas import RecurringRuleCreate
    from patrimonio_core.services.recurring import create_rule

    acc = _seed_account(storage, "CHIPS")
    for category, end in (("Housing", None), ("Health", "2020-03")):
        data = RecurringRuleCreate(
            kind="fixed",
            description=category,
            to_account=acc.id,
            amount_cents=100,
            category=category,
            start_period="2020-01",
            end_period=end,
        )
        create_rule(data, storage)
    active, finished = client.get("/transactions").text.split("data-category-filter-bar=")[1:]
    assert active.startswith('"active-fixed"')
    assert finished.startswith('"finished-fixed"')
    assert 'data-category-chip="Housing"' in active
    assert 'data-category-chip="Health"' not in active
    assert 'data-category-chip="Health"' in finished
    assert 'data-category-chip="Housing"' not in finished


@pytest.mark.integration
def test_finishing_a_fixed_rule(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "FINISH")
    rule = {"kind": "fixed", "description": "Gym", "from_account": acc.id, "amount_str": "10"}
    page = client.post("/recurring", data=rule).text
    rule_id = storage.recurring_rules.all()[0].id
    url = f"/recurring/{rule_id}/finish"
    period = current_period()
    assert f'hx-post="{url}"' in _tables(page)["active-fixed"]
    assert "não foi lançado" in page  # the confirmation says that this month will be left out
    page = client.post(f"/recurring/{rule_id}/post", data={"period": period}).text
    assert "não foi lançado" not in page

    tables = _tables(client.post(url).text)
    assert "Gym" not in tables["active-fixed"]
    finished = tables["finished-fixed"].split("</table>")[0]
    assert "Gym" in finished
    assert ">Fim</th>" in finished
    assert f">{period}</td>" in finished
    assert "/finish" not in finished
    assert client.post(url).status_code == 422


@pytest.mark.integration
def test_only_fixed_rules_that_started_can_be_finished(
    client: TestClient, storage: Storage
) -> None:
    acc = _seed_account(storage, "LATER")
    rule = {"description": "X", "from_account": acc.id, "amount_str": "10"}
    client.post("/recurring", data=rule | {"kind": "installment", "installments": "3"})
    page = client.post("/recurring", data=rule | {"kind": "fixed", "start_period": "2099-01"}).text
    assert "/finish" not in page


@pytest.mark.integration
@pytest.mark.parametrize("path", ["/transactions", "/accounts/FORM"])
def test_the_form_of_a_rule_explains_every_field(
    client: TestClient, storage: Storage, path: str
) -> None:
    _seed_account(storage, "FORM")
    page = client.get(path).text
    form = page.split("data-rule-form")[1].split("</form>")[0]
    names = re.findall(r'<(?:input|select|textarea) [^>]*id="rule-(\w+)"', form)
    assert sorted(names) == sorted(
        ["description", "amount_str", "from_account", "to_account", "day_of_month"]
        + ["start_period", "end_period", "installments", "category", "tags", "notes"]
    )
    for name in names:
        assert re.search(rf'id="rule-{name}-hint">[^<]{{20,}}</p>', form), name
        assert f'aria-describedby="rule-{name}-hint"' in form
    assert form.count('name="kind"') == 2
    assert f'value="{current_period()}"' in form
    tabs = re.findall(r'data-tab="([\w-]+)"', form)
    assert tabs == ["rule-payment", "rule-schedule", "rule-details"]
    assert ("selected" in form) == (path != "/transactions")  # the account of the page


@pytest.mark.integration
def test_the_form_of_a_rule_names_the_tag_of_the_fixed_costs(
    client: TestClient, storage: Storage
) -> None:
    assert "conta como despesa fixa" not in client.get("/transactions").text
    storage.settings.save(Setting(key="fixed_expense_tag", value="home"))
    assert "Com “home”, conta como despesa fixa" in client.get("/transactions").text


@pytest.mark.integration
def test_adding_a_rule_from_the_past_loads_the_entries_again(
    client: TestClient, storage: Storage
) -> None:
    acc = _seed_account(storage, "PAST")
    rule = {"kind": "fixed", "description": "R", "to_account": acc.id, "amount_str": "1"}
    started = client.post("/recurring", data=rule | {"start_period": "2024-01"})
    assert started.headers["HX-Trigger"] == "entries-changed"
    starting = client.post("/recurring", data=rule | {"start_period": current_period()})
    assert "HX-Trigger" not in starting.headers


@pytest.mark.integration
def test_removing_a_rule_asks_once_with_every_choice(client: TestClient, storage: Storage) -> None:
    acc = _seed_account(storage, "ONCE")
    rule = {"kind": "fixed", "description": "Gym", "from_account": acc.id, "amount_str": "10"}
    page = client.post("/recurring", data=rule).text
    url = f"/recurring/{storage.recurring_rules.all()[0].id}"
    assert f'hx-get="{url}/delete"' in page
    assert "hx-delete" not in page

    dialog = client.get(f"{url}/delete").text
    assert "Gym" in dialog
    assert re.findall(r'hx-delete="([^"]+)"', dialog) == [
        f"{url}?delete_txns=false",
        f"{url}?delete_txns=true",
    ]
    assert client.get("/recurring/9999/delete").status_code == 404


@pytest.mark.integration
def test_status_and_accounts_of_the_rules(client: TestClient, storage: Storage) -> None:
    account = Account(
        code="ACC1", name="Joint account", tier="immediate", opening_date="2024-01-01"
    )
    account = storage.accounts.save(account)
    period, following = current_period(), shift_period(current_period(), 1)
    rule = {"kind": "fixed", "from_account": account.id, "amount_str": "10"}
    for name in ("Pending", "Posted", "Skipped", "Later", "Ended"):
        start = {"Later": following}.get(name, "")
        client.post("/recurring", data=rule | {"description": name, "start_period": start})
    ids = {saved.description: saved.id for saved in storage.recurring_rules.all()}
    client.post(f"/recurring/{ids['Posted']}/post", data={"period": period})
    client.post(f"/recurring/{ids['Skipped']}/skip", data={"period": period})
    ended = storage.recurring_rules.get(ids["Ended"])
    assert ended
    last = shift_period(period, -1)
    storage.recurring_rules.save(ended.model_copy(update={"end_period": last}))

    page = client.get("/transactions").text.split('id="recurring-list"')[1]
    rows = {name: page.split(f"{name}</td>")[1].split("</tr>")[0] for name in ids}
    statuses = {
        name: re.findall(r'class="rule-status rule-status--(\w+)">([^<]+)<', row)[0]
        for name, row in rows.items()
    }
    assert statuses == {
        "Pending": ("pending", "Pendente"),
        "Posted": ("posted", "Lançada"),
        "Skipped": ("skipped", "Pulada"),
        "Later": ("starts", f"Começa em {following}"),
        "Ended": ("finished", "Terminada"),
    }
    assert all("Joint account</td>" in row for row in rows.values())
    assert "ACC1" not in page
    editor = client.get(f"/recurring/{ids['Posted']}/field/from_account/edit").text
    assert ">Joint account</option>" in editor
    assert 'data-original="Joint account"' in editor
