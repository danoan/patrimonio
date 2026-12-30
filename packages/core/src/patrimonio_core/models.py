"""Entities (what a storage persists) and the results computed from them.

An entity with an `id` of 0 has not been stored yet; `Storage` assigns the real one.
Dates are ISO strings ('YYYY-MM-DD') and periods are 'YYYY-MM'. Money is integer cents.
"""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

TIERS = ("immediate", "deferred", "allocated")
CATEGORY_GROUPS = ("savings", "expenses", "leisure")
ACCOUNT_TYPES = ("checking", "savings", "variable")
CURRENCIES = ("EUR", "USD")


def _now() -> str:
    return datetime.now(UTC).isoformat()


# --- Entities ---------------------------------------------------------------


class Account(BaseModel):
    id: int = 0
    code: str  # unique
    name: str
    tier: str  # one of TIERS
    account_type: str = "checking"  # one of ACCOUNT_TYPES
    currency: str = "EUR"
    opening_cents: int = 0
    opening_date: str
    active: bool = True
    sort_order: int = 0


class AccountValuation(BaseModel):
    """Manually recorded mark-to-market balance, for accounts whose value moves
    independently of ledger flows (e.g. assurance-vie wrappers)."""

    account_id: int
    period: str
    balance_cents: int
    created_at: str = Field(default_factory=_now)


class Txn(BaseModel):
    id: int = 0
    date: str
    from_account: int | None = None
    to_account: int | None = None
    amount_cents: int = Field(gt=0)
    category: str | None = None
    comment: str | None = None
    tags: str | None = None  # comma-separated, free text
    recurring_id: int | None = None
    trade_id: int | None = None
    source_year: int | None = None
    needs_resolution: bool = False
    resolved_txn_id: int | None = None
    resolution_note: str | None = None
    created_at: str = Field(default_factory=_now)


class TxnNote(BaseModel):
    id: int = 0
    txn_id: int
    text: str
    created_at: str = Field(default_factory=_now)


class RecurringRule(BaseModel):
    id: int = 0
    kind: str  # 'fixed' | 'installment'
    description: str
    from_account: int | None = None
    to_account: int | None = None
    amount_cents: int
    category: str | None = None
    day_of_month: int = 1
    start_period: str | None = None
    end_period: str | None = None  # inclusive; None = open-ended
    installments: int | None = None
    active: bool = True
    notes: str | None = None
    tags: str | None = None  # comma-separated, free text
    created_at: str = Field(default_factory=_now)


class RecurringEvent(BaseModel):
    id: int = 0
    rule_id: int
    period: str
    status: str  # 'posted' | 'skipped'
    amount_cents: int | None = None
    txn_id: int | None = None  # None when skipped, or once the transaction is deleted
    created_at: str = Field(default_factory=_now)


class Instrument(BaseModel):
    id: int = 0
    ticker: str  # unique
    name: str | None = None
    currency: str = "EUR"


class Trade(BaseModel):
    id: int = 0
    instrument_id: int
    kind: str  # 'buy' | 'sell'
    date: str
    qty: int
    price_cents: int
    order_cost_cents: int = 0
    realized_cents: int | None = None
    tax_reserved_cents: int | None = None
    is_opening: bool = False
    source_year: int | None = None
    created_at: str = Field(default_factory=_now)


class Price(BaseModel):
    instrument_id: int
    as_of: str
    price_cents: int


class UsdEvent(BaseModel):
    id: int = 0
    instrument_id: int | None = None
    date: str
    kind: str  # 'vesting' | 'sale'
    qty: int | None = None  # unknown for the events recorded before it was asked for
    gross_usd_cents: int
    net_usd_cents: int
    fx_eur_per_usd: float
    landed_txn_id: int | None = None
    created_at: str = Field(default_factory=_now)


class Person(BaseModel):
    id: int = 0
    name: str
    gross_cents: int
    net_before_taxes_cents: int  # actual monthly take-home pay before PAS is withheld
    net_taxable_cents: int  # net taxable income — base for the withholding tax (PAS)
    net_taxable_avg_cents: int  # 12-month average — base for the income tax estimate
    withholding_rate: float  # withholding tax rate (PAS), e.g. 0.224 for 22.4%


class Payslip(BaseModel):
    """What a person earned in a month, as their payslip says."""

    person_id: int
    period: str  # 'YYYY-MM'
    gross_cents: int
    net_before_taxes_cents: int
    net_taxable_cents: int
    withholding_rate: float
    created_at: str = Field(default_factory=_now)


PayslipField = Literal[
    "gross_cents", "net_before_taxes_cents", "net_taxable_cents", "withholding_rate"
]


class PayslipAmounts(BaseModel):
    """Those of the month, named as in `Person`."""

    gross_cents: int
    net_before_taxes_cents: int
    net_taxable_cents: int
    withholding_rate: float


class PayslipValues(BaseModel):
    """Those of `PayslipAmounts` that are certain, when not all of them are."""

    gross_cents: int | None = None
    net_before_taxes_cents: int | None = None
    net_taxable_cents: int | None = None
    withholding_rate: float | None = None


class PayslipProblem(BaseModel):
    """Why a payslip is refused."""

    reason: Literal[
        "too_large",
        "not_pdf",
        "unreadable",  # damaged, or protected with a password
        "no_reader",  # the programs that read PDFs are not installed
        "missing",
        "several",
        "contradiction",
        "no_month",
        "no_person",
    ]
    fields: list[PayslipField] = []  # the amounts that are the reason, if any


class PayslipReading(BaseModel):
    """Either the amounts or the problem, with what is certain in spite of it."""

    amounts: PayslipAmounts | None = None
    certain: PayslipValues = PayslipValues()
    period: str | None = None  # 'YYYY-MM', if it is certain
    person_id: int | None = None  # whose it is, if it is certain
    text: str = Field(default="", exclude=True, repr=False)  # private: it does not leave the API
    problem: PayslipProblem | None = None


class Agent(BaseModel):
    """A program that connects through the MCP server."""

    id: int = 0
    client_id: str
    name: str
    token_hash: str  # the token itself is not kept
    created_at: str = Field(default_factory=_now)
    last_used_at: str | None = None


class TaxBracket(BaseModel):
    id: int = 0
    lower_cents: int
    upper_cents: int
    rate: float


class ExpectedYield(BaseModel):
    account_id: int
    annual_rate: float


class Setting(BaseModel):
    key: str
    value: str


class CategoryGroup(BaseModel):
    category: str
    group: str = "expenses"  # one of CATEGORY_GROUPS


class NetworthSnapshot(BaseModel):
    period: str
    tier: str
    total_cents: int


class Change(BaseModel):
    """What one request or command changed, in the history."""

    id: int = 0
    at: str = Field(default_factory=_now)
    made_by: str  # 'web', 'cli' or the client id of an agent
    agent_name: str | None = None  # copied: the agent may be revoked later
    undoes: int | None = None  # the change that this one undid
    undone_by: int | None = None  # the change that undid this one, while that is in effect


class ChangedRow(BaseModel):
    """One entity before and after a change. None: it did not exist."""

    id: int = 0
    change_id: int
    entity: str  # the repository of `Storage` it is in
    key: str  # tells it apart from the others in there
    before: dict[str, Any] | None
    after: dict[str, Any] | None


# --- Computed results -------------------------------------------------------


class StatementRow(BaseModel):
    txn: Txn
    running_balance: int
    direction: str  # 'in' | 'out'


class AccountBalance(BaseModel):
    account_id: int
    balance_cents: int  # as of today
    with_later_cents: int | None = None  # with the entries dated after today, if they change it
    valuation_period: str | None = None  # the month of the valuation it comes from, if any


class AccountStatement(AccountBalance):
    rows: list[StatementRow]


class TxnFilter(BaseModel):
    """Which transactions to list: those that match everything given. Blank texts are ignored."""

    date_from: str | None = None  # both dates included
    date_to: str | None = None
    text: str | None = None  # in the comment, category, tags or notes, in any case
    category: str | None = None
    tag: str | None = None
    account_id: int | None = None  # on either side
    # Those flagged for tracking and not resolved yet.
    pending: Literal["exclude", "only", "include"] = "exclude"

    @field_validator("date_from", "date_to", "text", "category", "tag")
    @classmethod
    def _blank_is_none(cls, value: str | None) -> str | None:
        return (value or "").strip() or None


class TxnPage(BaseModel):
    txns: list[Txn]
    page: int
    page_size: int
    total: int
    total_pages: int


class WordUse(BaseModel):
    """A category or a tag."""

    word: str
    entries: int
    last_date: str | None  # of the latest entry with it


class WordsInUse(BaseModel):
    categories: list[WordUse]
    tags: list[WordUse]
    expense_tag: str | None  # the one that marks expenses, chosen in the settings


class EntryTotals(BaseModel):
    group: str | None  # None: the entries without a category, tag...
    currency: str
    expenses_cents: int  # entries with the expenses tag, whatever their accounts
    other_out_cents: int  # what went outside without the tag
    other_in_cents: int  # what came from outside without the tag
    entries: int


class PendingRule(BaseModel):
    period: str
    rule: RecurringRule


class EntrySummary(BaseModel):
    expense_tag: str | None
    totals: list[EntryTotals]  # one per currency
    groups: list[EntryTotals]  # empty unless grouped
    pending_rules: list[PendingRule]  # in those dates, and therefore not in the totals


class AccountFlow(BaseModel):
    txn: Txn
    direction: Literal["in", "out"]  # of the account it is given for


class AccountFlows(BaseModel):
    """What went through an account."""

    account_id: int
    currency: str
    in_cents: int
    out_cents: int
    net_cents: int  # in − out
    flows: list[AccountFlow]


class AccountPerformance(BaseModel):
    market_value_cents: int
    net_contributed_cents: int
    unrealized_gain_cents: int
    unrealized_gain_pct: float | None  # None if nothing has been contributed yet


class ValuationPoint(BaseModel):
    period: str
    balance_cents: int
    contributions_cents: int  # net ledger flow during this period
    gain_cents: int  # (balance − prev_balance) − contributions: market-driven change
    gain_pct: float | None  # gain / prev_balance


class ValuationReport(BaseModel):
    history: list[ValuationPoint]
    performance: AccountPerformance | None  # None if nothing has been recorded yet


class Networth(BaseModel):
    tier_totals: dict[str, int]
    grand_total: int


class MonthlyNetworth(Networth):
    period: str


class MonthProjection(Networth):
    period: str
    balances: dict[int, int]  # account_id → cents
    cautious_total: int
    optimistic_total: int


class ProjectionChange(BaseModel):
    """Where the difference between the first total and the last one comes from."""

    rules_cents: int
    irregular_cents: int
    returns_cents: int
    recorded_cents: int  # entries dated in later months, and accounts that open in them


class IrregularMoney(BaseModel):
    """What moves without a recurring rule, on average, in the past months from the first period
    to the last one. They are None if nothing was recorded in them."""

    first_period: str | None
    last_period: str | None
    monthly_in_cents: int
    monthly_out_cents: int
    exceptional_tag: str | None  # that of the entries left out


class Projection(BaseModel):
    starting_total: int  # at the end of the current month
    months: list[MonthProjection]
    change: ProjectionChange
    irregular: IrregularMoney


class ApplyOption(BaseModel):
    period: str
    pending_count: int


class RecurringOverview(BaseModel):
    """Everything needed to display the rules as of one period."""

    period: str
    active_rules: list[RecurringRule]
    finished_rules: list[RecurringRule]
    pending_ids: list[int]  # rules with no event yet for `period`
    handled: dict[int, str]  # rule_id → "posted" or "skipped", for `period`
    progress: dict[int, tuple[int, int]]  # rule_id → (posted, total installments)
    left: dict[int, int]  # rule_id → installments not posted nor skipped yet


class Position(BaseModel):
    instrument: Instrument
    qty: int
    avg_cost_cents: int
    current_price_cents: int | None  # None if no price was ever recorded
    unrealized_cents: int | None  # None without a price


class StockTotals(BaseModel):
    """Of the stocks in euros."""

    invested_cents: int  # average cost of the shares held
    value_cents: int | None  # None if a stock held has no price
    unrealized_cents: int | None  # None if a stock held has no price
    realized_cents: int  # of every sale, including stocks no longer held
    tickers_without_price: list[str]


class InstrumentPrice(BaseModel):
    instrument_id: int
    price_cents: int | None  # None if no price was ever recorded


class InstrumentDetail(BaseModel):
    instrument: Instrument
    position: Position | None
    trades: list[Trade]


class UsdTotals(BaseModel):
    total_gross_usd_cents: int
    total_net_usd_cents: int
    total_withholding_usd_cents: int
    total_euro_net_cents: int


class UsdReport(BaseModel):
    events: list[UsdEvent]
    totals: UsdTotals


class PersonNetIncome(BaseModel):
    person: Person
    withholding_cents: int
    net_income_cents: int


class PersonSplit(PersonNetIncome):
    """Its amounts are those of the dates of the split, and not the ones `person` has now."""

    gross_cents: int
    net_before_taxes_cents: int
    withholding_rate: float
    estimated_months: int  # how many had no payslip
    proportion: Decimal
    contribution_cents: int
    personal_cents: int


class Split(BaseModel):
    people: list[PersonSplit]
    total_net_income_cents: int
    total_fixed_cents: int
    contribution_rate: Decimal
    start_date: date
    end_date: date


class IncomeTaxResult(BaseModel):
    person_name: str
    gross_annual_cents: int
    deduction_cents: int
    taxable_cents: int
    annual_tax_cents: int
    monthly_tax_cents: int
    effective_rate: float
    delta_cents: int  # monthly_tax_cents − declared PAS: bracket calc vs. declared rate


class IncomeTaxReport(BaseModel):
    results: list[IncomeTaxResult]
    brackets: list[TaxBracket]


class HouseholdSettings(BaseModel):
    pfu: str  # flat tax rate on capital gains, as a decimal string
    fixed_expense_tag: str | None
    exceptional_tag: str | None  # of the entries that the projection leaves out
    available_tags: list[str]


class AgentInfo(BaseModel):
    """What can be shown of an agent."""

    id: int
    client_id: str
    name: str
    created_at: str
    last_used_at: str | None


class NewAgent(BaseModel):
    agent: AgentInfo
    token: str  # only known now


class Maker(BaseModel):
    """Who makes changes. See `Change` for the fields."""

    made_by: str
    agent_name: str | None = None


class HistoryEntry(BaseModel):
    change: Change
    kind: Literal["change", "undo", "redo"]
    undoable: bool  # unless a later change depends on it: see `UndoBlocker`
    rows: list[ChangedRow]
    names: dict[str, str]  # of what the rows refer to: {"accounts/3": "CC"}


class HistoryPage(BaseModel):
    entries: list[HistoryEntry]  # newest first
    total: int
    makers: list[Maker]  # everyone in the history, whatever was chosen


class UndoBlocker(BaseModel):
    """Why a change cannot be undone."""

    reason: Literal["undone", "agent", "later_change", "shares", "outside"]
    change: HistoryEntry | None = None  # the later one that depends on it
