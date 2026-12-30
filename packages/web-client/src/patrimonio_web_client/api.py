"""Typed client for the web API."""

from functools import cache
from typing import Annotated, Any
from urllib.parse import quote

import httpx2
from fastapi import Depends, Request
from pydantic import BaseModel, TypeAdapter

from patrimonio_core.models import (
    Account,
    AccountBalance,
    AccountFlows,
    AccountStatement,
    AccountValuation,
    AgentInfo,
    ApplyOption,
    CategoryGroup,
    EntrySummary,
    ExpectedYield,
    HistoryEntry,
    HistoryPage,
    HouseholdSettings,
    IncomeTaxReport,
    Instrument,
    InstrumentDetail,
    InstrumentPrice,
    Maker,
    MonthlyNetworth,
    Networth,
    NewAgent,
    Payslip,
    PayslipReading,
    Person,
    PersonNetIncome,
    Position,
    Projection,
    RecurringEvent,
    RecurringOverview,
    RecurringRule,
    Split,
    StockTotals,
    Trade,
    Txn,
    TxnFilter,
    TxnNote,
    TxnPage,
    UndoBlocker,
    UsdEvent,
    UsdReport,
    ValuationReport,
)
from patrimonio_core.schemas import (
    AccountCreate,
    AccountUpdate,
    AccountValuationCreate,
    AgentCreate,
    BracketInput,
    CategoryGroupInput,
    ExceptionalTagInput,
    ExpectedYieldInput,
    FixedExpenseTagInput,
    InstrumentCreate,
    PayslipInput,
    PeriodInput,
    PersonCreate,
    PersonUpdate,
    PfuInput,
    PostPendingInput,
    PriceInput,
    RecurringRuleCreate,
    RecurringRuleUpdate,
    TradeCreate,
    TxnCreate,
    TxnNoteCreate,
    TxnResolution,
    TxnUpdate,
    UsdEventCreate,
    UsdEventUpdate,
)


class ApiError(Exception):
    def __init__(self, status: int, detail: str) -> None:
        super().__init__(f"{status}: {detail}")
        self.status = status
        self.detail = detail


class ApiRefusedError(ApiError):
    """The API works, but this request is invalid (422) or about something missing (404)."""


class ApiNotFoundError(ApiRefusedError):
    pass


_ERRORS = {404: ApiNotFoundError, 422: ApiRefusedError}


@cache
def _adapter(returns: Any) -> TypeAdapter[Any]:
    return TypeAdapter(returns)


def _json(body: BaseModel) -> Any:
    # Unset fields are left out: in an update they mean "keep the current value".
    return body.model_dump(mode="json", exclude_unset=True)


def _checked(response: httpx2.Response) -> httpx2.Response:
    if response.is_error:
        try:
            detail = str(response.json()["detail"])
        except (ValueError, KeyError, TypeError):
            detail = response.text
        raise _ERRORS.get(response.status_code, ApiError)(response.status_code, detail)
    return response


_LARGEST_PAGE = 500  # that the API accepts
_OCR_SECONDS = 180


class ApiClient:
    def __init__(self, http: httpx2.Client) -> None:
        self._http = http

    def _send(self, method: str, path: str, body: Any = None, **params: object) -> httpx2.Response:
        if isinstance(body, BaseModel):
            body = _json(body)
        given = {name: str(value) for name, value in params.items() if value is not None}
        return _checked(self._http.request(method, path, json=body, params=given))

    def _call[T](
        self, returns: type[T], method: str, path: str, body: Any = None, **params: object
    ) -> T:
        response = self._send(method, path, body, **params)
        return _adapter(returns).validate_json(response.content)

    # --- Accounts ---

    def accounts(self, active_only: bool = True) -> list[Account]:
        return self._call(list[Account], "GET", "/accounts", active_only=active_only)

    def account(self, account_id: int) -> Account:
        return self._call(Account, "GET", f"/accounts/{account_id}")

    def account_by_code(self, code: str) -> Account:
        return self._call(Account, "GET", f"/accounts/by-code/{quote(code, safe='')}")

    def create_account(self, data: AccountCreate) -> Account:
        return self._call(Account, "POST", "/accounts", data)

    def update_account(self, account_id: int, changes: AccountUpdate) -> Account:
        return self._call(Account, "PATCH", f"/accounts/{account_id}", changes)

    def balances(self) -> dict[int, int]:
        return self._call(dict[int, int], "GET", "/balances")

    def balance(self, account_id: int) -> AccountBalance:
        return self._call(AccountBalance, "GET", f"/accounts/{account_id}/balance")

    def statement(self, account_id: int) -> AccountStatement:
        return self._call(AccountStatement, "GET", f"/accounts/{account_id}/statement")

    def valuations(self, account_id: int) -> ValuationReport:
        return self._call(ValuationReport, "GET", f"/accounts/{account_id}/valuations")

    def record_valuation(self, account_id: int, data: AccountValuationCreate) -> AccountValuation:
        return self._call(AccountValuation, "POST", f"/accounts/{account_id}/valuations", data)

    def delete_valuation(self, account_id: int, period: str) -> None:
        self._send("DELETE", f"/accounts/{account_id}/valuations/{quote(period, safe='')}")

    def expected_yield(self, account_id: int) -> ExpectedYield:
        return self._call(ExpectedYield, "GET", f"/accounts/{account_id}/expected-yield")

    def set_expected_yield(self, account_id: int, data: ExpectedYieldInput) -> ExpectedYield:
        return self._call(ExpectedYield, "PUT", f"/accounts/{account_id}/expected-yield", data)

    # --- Transactions ---

    def transactions(self, chosen: TxnFilter, count: int) -> tuple[list[Txn], int]:
        """The latest `count` transactions that match, and how many there are in all."""
        size = min(count, _LARGEST_PAGE)
        txns: list[Txn] = []
        page = 1
        while True:
            found = self._call(
                TxnPage,
                "GET",
                "/transactions",
                **chosen.model_dump(),
                page=page,
                page_size=size,
            )
            txns += found.txns
            if len(txns) >= count or page >= found.total_pages:
                return txns[:count], found.total
            page += 1

    def flows_by_account(self, chosen: TxnFilter) -> list[AccountFlows]:
        """What the entries that match moved in each account, those to resolve included."""
        return self._call(
            list[AccountFlows], "GET", "/transactions/by-account", **chosen.model_dump()
        )

    def categories(self) -> list[str]:
        return self._call(list[str], "GET", "/transactions/categories")

    def pending_transactions(self) -> list[Txn]:
        return self._call(list[Txn], "GET", "/transactions/pending")

    def expenses_by_category(self, start: str, end: str) -> EntrySummary:
        return self._call(
            EntrySummary,
            "GET",
            "/transactions/summary",
            date_from=start,
            date_to=end,
            group_by="category",
        )

    def search_transactions(self, query: str, exclude_id: int) -> list[Txn]:
        return self._call(list[Txn], "GET", "/transactions/search", q=query, exclude_id=exclude_id)

    def created_by_agents(self) -> dict[int, Maker]:
        """Who created it by transaction id, for those created by an agent."""
        return self._call(dict[int, Maker], "GET", "/transactions/agents")

    def note_counts(self) -> dict[int, int]:
        """Number of notes by transaction id, for the transactions that have any."""
        return self._call(dict[int, int], "GET", "/transactions/note-counts")

    def transaction(self, txn_id: int) -> Txn:
        return self._call(Txn, "GET", f"/transactions/{txn_id}")

    def create_transaction(self, data: TxnCreate) -> Txn:
        return self._call(Txn, "POST", "/transactions", data)

    def update_transaction(self, txn_id: int, changes: TxnUpdate) -> Txn:
        return self._call(Txn, "PATCH", f"/transactions/{txn_id}", changes)

    def delete_transaction(self, txn_id: int) -> None:
        self._send("DELETE", f"/transactions/{txn_id}")

    def resolve_transaction(self, txn_id: int, data: TxnResolution) -> Txn:
        return self._call(Txn, "PUT", f"/transactions/{txn_id}/resolution", data)

    def unresolve_transaction(self, txn_id: int) -> Txn:
        return self._call(Txn, "DELETE", f"/transactions/{txn_id}/resolution")

    def notes(self, txn_id: int) -> list[TxnNote]:
        return self._call(list[TxnNote], "GET", f"/transactions/{txn_id}/notes")

    def add_note(self, txn_id: int, data: TxnNoteCreate) -> TxnNote:
        return self._call(TxnNote, "POST", f"/transactions/{txn_id}/notes", data)

    def delete_note(self, note_id: int) -> None:
        self._send("DELETE", f"/transactions/notes/{note_id}")

    # --- Recurring rules ---

    def recurring_overview(self, period: str | None = None) -> RecurringOverview:
        """What is pending is that of the period (default: the current month)."""
        return self._call(RecurringOverview, "GET", "/recurring-rules/overview", period=period)

    def recurring_rule(self, rule_id: int) -> RecurringRule:
        return self._call(RecurringRule, "GET", f"/recurring-rules/{rule_id}")

    def create_recurring_rule(self, data: RecurringRuleCreate) -> RecurringRule:
        return self._call(RecurringRule, "POST", "/recurring-rules", data)

    def update_recurring_rule(self, rule_id: int, changes: RecurringRuleUpdate) -> RecurringRule:
        return self._call(RecurringRule, "PATCH", f"/recurring-rules/{rule_id}", changes)

    def delete_recurring_rule(self, rule_id: int, delete_txns: bool) -> None:
        self._send("DELETE", f"/recurring-rules/{rule_id}", delete_txns=delete_txns)

    def apply_options(self) -> list[ApplyOption]:
        return self._call(list[ApplyOption], "GET", "/recurring-rules/apply-options")

    def post_pending_rules(self, data: PostPendingInput) -> list[RecurringEvent]:
        return self._call(list[RecurringEvent], "POST", "/recurring-rules/post-pending", data)

    def post_recurring_rule(self, rule_id: int, data: PeriodInput) -> RecurringEvent:
        return self._call(RecurringEvent, "POST", f"/recurring-rules/{rule_id}/post", data)

    def skip_recurring_rule(self, rule_id: int, data: PeriodInput) -> RecurringEvent:
        return self._call(RecurringEvent, "POST", f"/recurring-rules/{rule_id}/skip", data)

    def finish_recurring_rule(self, rule_id: int) -> RecurringRule:
        return self._call(RecurringRule, "POST", f"/recurring-rules/{rule_id}/finish")

    # --- Net worth ---

    def networth(self) -> Networth:
        return self._call(Networth, "GET", "/networth")

    def networth_history(self) -> list[MonthlyNetworth]:
        return self._call(list[MonthlyNetworth], "GET", "/networth/history")

    def projection(self, months: int) -> Projection:
        return self._call(Projection, "GET", "/projection", months=months)

    # --- Stocks and USD equity ---

    def positions(self) -> list[Position]:
        return self._call(list[Position], "GET", "/positions")

    def stock_totals(self) -> StockTotals:
        return self._call(StockTotals, "GET", "/positions/totals")

    def instruments(self) -> list[Instrument]:
        return self._call(list[Instrument], "GET", "/instruments")

    def create_instrument(self, data: InstrumentCreate) -> Instrument:
        return self._call(Instrument, "POST", "/instruments", data)

    def instrument_detail(self, ticker: str) -> InstrumentDetail:
        path = f"/instruments/by-ticker/{quote(ticker, safe='')}"
        return self._call(InstrumentDetail, "GET", path)

    def instrument_price(self, instrument_id: int) -> int | None:
        path = f"/instruments/{instrument_id}/price"
        return self._call(InstrumentPrice, "GET", path).price_cents

    def set_instrument_price(self, instrument_id: int, data: PriceInput) -> InstrumentPrice:
        return self._call(InstrumentPrice, "PUT", f"/instruments/{instrument_id}/price", data)

    def trades(self) -> list[Trade]:
        return self._call(list[Trade], "GET", "/trades")

    def record_trade(self, data: TradeCreate) -> Trade:
        return self._call(Trade, "POST", "/trades", data)

    def delete_trade(self, trade_id: int) -> None:
        self._send("DELETE", f"/trades/{trade_id}")

    def usd_report(self) -> UsdReport:
        return self._call(UsdReport, "GET", "/usd-events")

    def usd_event(self, event_id: int) -> UsdEvent:
        return self._call(UsdEvent, "GET", f"/usd-events/{event_id}")

    def record_usd_event(self, data: UsdEventCreate) -> UsdEvent:
        return self._call(UsdEvent, "POST", "/usd-events", data)

    def update_usd_event(self, event_id: int, changes: UsdEventUpdate) -> UsdEvent:
        return self._call(UsdEvent, "PATCH", f"/usd-events/{event_id}", changes)

    # --- Household ---

    def people(self) -> list[PersonNetIncome]:
        return self._call(list[PersonNetIncome], "GET", "/people")

    def person(self, person_id: int) -> Person:
        return self._call(Person, "GET", f"/people/{person_id}")

    def create_person(self, data: PersonCreate) -> Person:
        return self._call(Person, "POST", "/people", data)

    def update_person(self, person_id: int, changes: PersonUpdate) -> Person:
        return self._call(Person, "PATCH", f"/people/{person_id}", changes)

    def payslips(self) -> list[Payslip]:
        return self._call(list[Payslip], "GET", "/payslips")

    def read_payslip(self, pdf: bytes) -> PayslipReading:
        """Nothing is saved. It takes seconds if the payslip is scanned."""
        response = self._http.post(
            "/payslips/reading",
            content=pdf,
            headers={"Content-Type": "application/pdf"},
            timeout=_OCR_SECONDS,
        )
        return _adapter(PayslipReading).validate_json(_checked(response).content)

    def save_payslip(self, person_id: int, period: str, data: PayslipInput) -> Payslip:
        path = f"/people/{person_id}/payslips/{quote(period, safe='')}"
        return self._call(Payslip, "PUT", path, data)

    def delete_payslip(self, person_id: int, period: str) -> None:
        self._send("DELETE", f"/people/{person_id}/payslips/{quote(period, safe='')}")

    def split(self, start: str | None, end: str | None) -> Split:
        return self._call(Split, "GET", "/split", start=start, end=end)

    def monthly_splits(self) -> list[Split]:
        return self._call(list[Split], "GET", "/split/months")

    def income_tax(self) -> IncomeTaxReport:
        return self._call(IncomeTaxReport, "GET", "/income-tax")

    def replace_tax_brackets(self, brackets: list[BracketInput]) -> IncomeTaxReport:
        body = [_json(bracket) for bracket in brackets]
        return self._call(IncomeTaxReport, "PUT", "/income-tax/brackets", body)

    def reset_tax_brackets(self) -> IncomeTaxReport:
        return self._call(IncomeTaxReport, "POST", "/income-tax/brackets/reset")

    def settings(self) -> HouseholdSettings:
        return self._call(HouseholdSettings, "GET", "/settings")

    def agents(self) -> list[AgentInfo]:
        return self._call(list[AgentInfo], "GET", "/agents")

    def create_agent(self, data: AgentCreate) -> NewAgent:
        return self._call(NewAgent, "POST", "/agents", data)

    def revoke_agent(self, agent_id: int) -> None:
        self._send("DELETE", f"/agents/{agent_id}")

    def history(self, made_by: str | None, limit: int) -> HistoryPage:
        limit = min(limit, _LARGEST_PAGE)
        return self._call(HistoryPage, "GET", "/history", made_by=made_by, limit=limit)

    def change(self, change_id: int) -> HistoryEntry:
        return self._call(HistoryEntry, "GET", f"/history/{change_id}")

    def undo(self, change_id: int) -> None:
        self._send("POST", f"/history/{change_id}/undo")

    def undo_blocker(self, change_id: int) -> UndoBlocker | None:
        response = self._send("GET", f"/history/{change_id}/blocker")
        return None if response.json() is None else UndoBlocker.model_validate(response.json())

    def set_pfu(self, data: PfuInput) -> HouseholdSettings:
        return self._call(HouseholdSettings, "PUT", "/settings/pfu", data)

    def set_fixed_expense_tag(self, data: FixedExpenseTagInput) -> HouseholdSettings:
        return self._call(HouseholdSettings, "PUT", "/settings/fixed-expense-tag", data)

    def set_exceptional_tag(self, data: ExceptionalTagInput) -> HouseholdSettings:
        return self._call(HouseholdSettings, "PUT", "/settings/exceptional-tag", data)

    def category_groups(self) -> list[CategoryGroup]:
        return self._call(list[CategoryGroup], "GET", "/category-groups")

    def choose_category_group(self, data: CategoryGroupInput) -> list[CategoryGroup]:
        return self._call(list[CategoryGroup], "PUT", "/category-groups", data)


def _get_api(request: Request) -> ApiClient:
    return request.app.state.api


ApiDep = Annotated[ApiClient, Depends(_get_api)]
