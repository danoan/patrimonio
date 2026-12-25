"""Typed amounts must reach the database to the exact cent, whatever the form."""

import json

import pytest
from app.models.tables import (
    Account,
    AccountValuation,
    Instrument,
    Person,
    Price,
    RecurringRule,
    TaxBracket,
    Trade,
    Txn,
    UsdEvent,
)
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, select

# int(float("19.99") * 100) == 1998, and likewise for the others.
_AMOUNT, _CENTS = "19,99", 1999
_OTHER, _OTHER_CENTS = "1,16", 116


@pytest.fixture
def account_id(session: Session) -> int:
    account = Account(code="ACC", name="Acc", tier="immediate", opening_date="2024-01-01")
    session.add(account)
    session.add(Instrument(ticker="ABC"))
    session.commit()
    assert account.id is not None
    return account.id


def _only[T: SQLModel](session: Session, model: type[T]) -> T:
    session.expire_all()
    return session.exec(select(model)).one()


@pytest.mark.integration
def test_create_forms_store_exact_cents(
    client: TestClient, session: Session, account_id: int
) -> None:
    acc = str(account_id)
    txn = {"date": "2024-02-01", "amount_str": _AMOUNT, "to_account": acc}
    rule = {"kind": "fixed", "description": "R", "amount_str": _AMOUNT, "to_account": acc}
    trade = {"instrument_id": "1", "kind": "buy", "date": "2024-02-01", "qty": "1"}
    event = {"date": "2024-02-01", "kind": "sale", "fx_str": "0,9"}
    person = {
        "name": "Ana",
        "gross_str": _AMOUNT,
        "net_before_taxes_str": _OTHER,
        "net_taxable_str": _AMOUNT,
        "net_taxable_avg_str": _OTHER,
        "withholding_str": "0,07",
    }
    for url, data in (
        ("/transactions", txn),
        (f"/accounts/{acc}/transactions", txn),
        ("/recurring", rule),
        (f"/accounts/{acc}/valuations", {"period": "2024-02", "balance_str": _AMOUNT}),
        ("/stocks/trades", {**trade, "price_str": _AMOUNT, "order_cost_str": _OTHER}),
        ("/stocks-usd/events", {**event, "gross_str": _AMOUNT, "net_str": _OTHER}),
        ("/settings/people", person),
        ("/income-tax/brackets", {"brackets_json": json.dumps([[1.16, 19.99, 0.11]])}),
    ):
        response = client.post(url, data=data)
        assert response.status_code == 200, (url, response.text)

    assert [t.amount_cents for t in session.exec(select(Txn)).all()] == [_CENTS, _CENTS]
    assert _only(session, RecurringRule).amount_cents == _CENTS
    assert _only(session, AccountValuation).balance_cents == _CENTS
    stored_trade = _only(session, Trade)
    assert (stored_trade.price_cents, stored_trade.order_cost_cents) == (_CENTS, _OTHER_CENTS)
    stored_event = _only(session, UsdEvent)
    assert (stored_event.gross_usd_cents, stored_event.net_usd_cents) == (_CENTS, _OTHER_CENTS)
    ana = _only(session, Person)
    assert (ana.gross_cents, ana.net_before_taxes_cents) == (_CENTS, _OTHER_CENTS)
    assert (ana.net_taxable_cents, ana.net_taxable_avg_cents) == (_CENTS, _OTHER_CENTS)
    assert ana.withholding_rate == 0.0007
    bracket = _only(session, TaxBracket)
    assert (bracket.lower_cents, bracket.upper_cents) == (_OTHER_CENTS, _CENTS)


@pytest.mark.integration
def test_new_account_opening_balance_is_exact(client: TestClient, session: Session) -> None:
    data = {
        "code": "N",
        "name": "N",
        "tier": "immediate",
        "opening_date": "2024-01-01",
        "opening_str": _AMOUNT,
    }
    assert client.post("/accounts", data=data).status_code == 200
    assert _only(session, Account).opening_cents == _CENTS


@pytest.mark.integration
def test_inline_edits_store_exact_cents(
    client: TestClient, session: Session, account_id: int
) -> None:
    session.add(Txn(date="2024-02-01", to_account=account_id, amount_cents=1))
    session.add(RecurringRule(kind="fixed", description="R", to_account=account_id, amount_cents=1))
    session.add(
        UsdEvent(
            date="2024-02-01", kind="sale", gross_usd_cents=1, net_usd_cents=1, fx_eur_per_usd=1
        )
    )
    session.add(
        Person(
            name="Ana",
            gross_cents=1,
            net_before_taxes_cents=1,
            net_taxable_cents=1,
            net_taxable_avg_cents=1,
            withholding_rate=0,
        )
    )
    session.commit()

    person_fields = (
        "gross_cents",
        "net_before_taxes_cents",
        "net_taxable_cents",
        "net_taxable_avg_cents",
    )
    urls = [
        f"/accounts/{account_id}/field/opening_cents",
        "/transactions/1/field/amount_cents",
        "/recurring/1/field/amount_cents",
        "/stocks/instruments/1/price",
        "/stocks-usd/events/1/field/gross_usd_cents",
        "/stocks-usd/events/1/field/net_usd_cents",
        *(f"/settings/people/1/field/{field}" for field in person_fields),
    ]
    for url in urls:
        assert client.patch(url, data={"value": _AMOUNT}).status_code == 200, url

    assert _only(session, Account).opening_cents == _CENTS
    assert _only(session, Txn).amount_cents == _CENTS
    assert _only(session, RecurringRule).amount_cents == _CENTS
    assert _only(session, Price).price_cents == _CENTS
    event = _only(session, UsdEvent)
    assert (event.gross_usd_cents, event.net_usd_cents) == (_CENTS, _CENTS)
    ana = _only(session, Person)
    assert [getattr(ana, field) for field in person_fields] == [_CENTS] * 4
