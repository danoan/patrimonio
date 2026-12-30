"""The tools that record something. The history has it under the name of the agent."""

import asyncio
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

from patrimonio_core import models
from patrimonio_core.money import parse_cents
from patrimonio_core.periods import current_period, next_period
from patrimonio_core.schemas import (
    InstrumentCreate,
    PostPendingInput,
    RecurringRuleCreate,
    TradeCreate,
    TxnCreate,
    UsdEventCreate,
)
from patrimonio_core.services.payslip_reader import MAX_BYTES
from patrimonio_core.services.usd import euro_net_cents
from patrimonio_mcp_server.answers import (
    Accounts,
    Amount,
    CreatedEntry,
    CreatedRule,
    Entry,
    Month,
    PostedRules,
    RecordedTrade,
    RecordedUsdEvent,
    Rule,
    RuleToPost,
    Tag,
    UploadedPayslip,
    units,
)
from patrimonio_mcp_server.api import ApiClient
from patrimonio_mcp_server.lookup import (
    all_accounts,
    all_people,
    api_for,
    as_in_use,
    find_account,
    find_person,
    words_in_use,
)

_ACCOUNTS_STAY = "The balances of the accounts did not change: no entry was created."

_AnotherOne = Annotated[
    bool,
    Field(
        description="One that looks the same as another already recorded is refused, as it may be "
        "the same. true: the user confirmed that it is another one."
    ),
]
_Ticker = Annotated[str, Field(pattern=r"^\s*[A-Za-z0-9][A-Za-z0-9.\-]*\s*$")]
_Quantity = Annotated[int, Field(gt=0, description="Whole shares")]
_Text = Annotated[str | None, Field(max_length=500)]


async def create_entry(
    context: Context,
    date: Annotated[date, Field(description="The day the money moves")],
    amount: Amount,
    from_account: Annotated[
        str | None,
        Field(description="The name or code of the account it leaves; null: from outside"),
    ] = None,
    to_account: Annotated[
        str | None,
        Field(description="The name or code of the account it enters; null: it goes outside"),
    ] = None,
    description: _Text = None,
    category: Annotated[
        str | None, Field(description="Preferably one in use: see list_categories_and_tags")
    ] = None,
    tags: Annotated[
        list[Tag],
        Field(description="Include the one that marks expenses if the household shares this cost"),
    ] = [],  # noqa: B006 - never changed, and None would be one more way to say no tags
    to_resolve: Annotated[
        bool,
        Field(description="Track it until something else happens, such as money lent coming back"),
    ] = False,
    another_one: _AnotherOne = False,
) -> CreatedEntry:
    """Record money that moves: a payment, an income, or a transfer between accounts. At least one
    account is needed. For something that a recurring rule pays, use post_recurring_rules instead.
    """
    api = api_for(context)
    accounts, words = await asyncio.gather(all_accounts(api), words_in_use(api))
    active = [account for account in accounts if account.active]
    category = (category or "").strip() or None
    remarks: list[str] = []
    if category is not None:
        category = as_in_use("category", category, words.categories, remarks)
    used_tags = [as_in_use("tag", tag, words.tags, remarks) for tag in tags]
    if date > date.today():
        remarks.append("It is dated after today, so the balances do not count it yet.")

    data = TxnCreate.model_construct(
        date=date.isoformat(),
        from_account=find_account(from_account, active).id if from_account else None,
        to_account=find_account(to_account, active).id if to_account else None,
        amount_cents=parse_cents(amount),
        category=category,
        comment=(description or "").strip() or None,
        tags=", ".join(dict.fromkeys(used_tags)) or None,
        needs_resolution=to_resolve,
    )
    txn = await api.post(models.Txn, "/transactions", data, refuse_repeated=not another_one)
    return CreatedEntry(entry=Entry.of(txn, Accounts(accounts), words.expense_tag), remarks=remarks)


async def create_recurring_rule(
    context: Context,
    kind: Annotated[
        Literal["fixed", "installment"],
        Field(description="installment: it ends by itself, after a number of them"),
    ],
    description: Annotated[str, Field(min_length=1, max_length=500)],
    amount: Annotated[Amount, Field(description="Of each month, in units: 1234.56")],
    first_month: Annotated[Month, Field(description="YYYY-MM: this month or a later one")],
    from_account: Annotated[
        str | None,
        Field(description="The name or code of the account it leaves; null: from outside"),
    ] = None,
    to_account: Annotated[
        str | None,
        Field(description="The name or code of the account it enters; null: it goes outside"),
    ] = None,
    installments: Annotated[
        int | None,
        Field(ge=1, le=600, description="How many: only for installments, which need it"),
    ] = None,
    last_month: Annotated[
        Month | None,
        Field(description="YYYY-MM, included: only for a fixed rule. null: it has no end"),
    ] = None,
    day_of_month: Annotated[int, Field(ge=1, le=28)] = 1,
    category: Annotated[
        str | None, Field(description="Preferably one in use: see list_categories_and_tags")
    ] = None,
    tags: Annotated[
        list[Tag],
        Field(description="Include the one that marks expenses if the household shares this cost"),
    ] = [],  # noqa: B006 - never changed
    notes: Annotated[str | None, Field(max_length=2000)] = None,
    another_one: _AnotherOne = False,
) -> CreatedRule:
    """Create a rule for money that moves every month, such as the rent, a loan, or savings put back
    in installments. At least one account is needed. It creates no entry: each month is posted with
    post_recurring_rules. For money that moves only once, use create_entry instead.
    """
    if not from_account and not to_account:
        raise ToolError("A rule needs at least one account")
    if first_month < current_period():
        raise ToolError(f"The first month cannot be before this one, {current_period()}")
    if kind == "installment" and installments is None:
        raise ToolError("Tell how many installments there are")
    if kind == "installment" and last_month is not None:
        raise ToolError("The last month of installments comes from their number: do not give it")
    if kind == "fixed" and installments is not None:
        raise ToolError("A fixed rule has no installments: give its last month, if it has one")

    api = api_for(context)
    accounts, words = await asyncio.gather(all_accounts(api), words_in_use(api))
    active = [account for account in accounts if account.active]
    category = (category or "").strip() or None
    remarks = ["No entry was created: the rule has to be posted each month."]
    if category is not None:
        category = as_in_use("category", category, words.categories, remarks)
    used_tags = [as_in_use("tag", tag, words.tags, remarks) for tag in tags]

    data = RecurringRuleCreate.model_construct(
        kind=kind,
        description=description,
        from_account=find_account(from_account, active).id if from_account else None,
        to_account=find_account(to_account, active).id if to_account else None,
        amount_cents=parse_cents(amount),
        category=category,
        day_of_month=day_of_month,
        start_period=first_month,
        end_period=last_month,
        installments=installments,
        notes=notes,
        tags=", ".join(dict.fromkeys(used_tags)) or None,
    )
    rule = await api.post(
        models.RecurringRule, "/recurring-rules", data, refuse_repeated=not another_one
    )
    overview = await api.get(models.RecurringOverview, "/recurring-rules/overview")
    return CreatedRule(rule=Rule.of(rule, overview, Accounts(accounts)), remarks=remarks)


async def post_recurring_rules(
    context: Context,
    month: Month,
    rules: Annotated[list[RuleToPost], Field(min_length=1)],
) -> PostedRules:
    """Create the entries of rules that are pending in a month: see list_recurring_rules. Up to next
    month only. If one of them cannot be posted, none is."""
    last = next_period(current_period())
    if month > last:
        raise ToolError(f"Rules can be posted up to next month only, {last}")
    if len({chosen.rule_id for chosen in rules}) < len(rules):
        raise ToolError("Each rule can be posted only once in a month")
    api = api_for(context)
    overview, accounts, words = await asyncio.gather(
        api.get(models.RecurringOverview, "/recurring-rules/overview", period=month),
        all_accounts(api),
        words_in_use(api),
    )
    usual = {r.id: r.amount_cents for r in overview.active_rules + overview.finished_rules}
    amounts: dict[int, int] = {}
    for chosen in rules:
        if chosen.rule_id not in overview.pending_ids:
            raise ToolError(f"Rule {chosen.rule_id} is not pending in {month}. Nothing was posted")
        amounts[chosen.rule_id] = (
            parse_cents(chosen.amount) if chosen.amount else usual[chosen.rule_id]
        )
    events = await api.post(
        list[models.RecurringEvent],
        "/recurring-rules/post-pending",
        PostPendingInput.model_construct(period=month, amounts=amounts),
    )
    txns = await asyncio.gather(
        *(api.get(models.Txn, f"/transactions/{event.txn_id}") for event in events)
    )
    named = Accounts(accounts)
    return PostedRules(
        month=month, entries=[Entry.of(txn, named, words.expense_tag) for txn in txns]
    )


async def _instrument(
    api: ApiClient, ticker: str, currency: str, may_create: bool, remarks: list[str]
) -> int:
    ticker = ticker.strip().upper()
    instruments = await api.get(list[models.Instrument], "/instruments")
    found = next((i for i in instruments if i.ticker.upper() == ticker), None)
    if found is not None:
        if found.currency != currency:
            raise ToolError(f"{ticker} is a stock in {found.currency}, not in {currency}")
        return found.id
    if not may_create:
        raise ToolError(f"There are no shares of {ticker} to sell")
    remarks.append(f"The ticker {ticker} is new.")
    data = InstrumentCreate(ticker=ticker, currency=currency)
    return (await api.post(models.Instrument, "/instruments", data)).id


async def record_eur_trade(
    context: Context,
    kind: Literal["buy", "sell"],
    ticker: _Ticker,
    date: date,
    quantity: _Quantity,
    price: Annotated[Amount, Field(description="Of one share, in euros: 1234.56")],
    order_costs: Annotated[Amount, Field(description="Of the whole order, in euros")] = "0",
    another_one: _AnotherOne = False,
) -> RecordedTrade:
    """Record a purchase or a sale of a stock in euros. It creates no entry in the accounts.

    Record several from the oldest to the newest: the gain of a sale is computed from the purchases
    recorded before it.
    """
    api = api_for(context)
    remarks = [_ACCOUNTS_STAY]
    instrument_id = await _instrument(api, ticker, "EUR", kind == "buy", remarks)
    data = TradeCreate(
        instrument_id=instrument_id,
        kind=kind,
        date=date.isoformat(),
        qty=quantity,
        price_cents=parse_cents(price),
        order_cost_cents=parse_cents(order_costs),
    )
    trade = await api.post(models.Trade, "/trades", data, refuse_repeated=not another_one)
    return RecordedTrade(
        id=trade.id,
        kind=trade.kind,
        ticker=ticker.strip().upper(),
        date=trade.date,
        quantity=trade.qty,
        price=units(trade.price_cents),
        order_costs=units(trade.order_cost_cents),
        realized_gain=None if trade.realized_cents is None else units(trade.realized_cents),
        tax_to_reserve=None
        if trade.tax_reserved_cents is None
        else units(trade.tax_reserved_cents),
        currency="EUR",
        remarks=remarks,
    )


async def record_usd_event(
    context: Context,
    kind: Annotated[
        Literal["vesting", "sale"], Field(description="vesting: shares received from the employer")
    ],
    ticker: _Ticker,
    date: date,
    quantity: _Quantity,
    gross_usd: Annotated[Amount, Field(description="The whole value, in dollars: 1234.56")],
    net_usd: Annotated[Amount, Field(description="After what was withheld, in dollars")],
    eur_per_usd: Annotated[
        str,
        Field(
            pattern=r"^\d{1,3}([.,]\d{1,8})?$",
            description="The exchange rate of the event: the euros for one dollar, such as 0.92. "
            "Ask the user if you were not told, never use one that you remember.",
        ),
    ],
    another_one: _AnotherOne = False,
) -> RecordedUsdEvent:
    """Record a vesting or a sale of a US stock, in dollars. It creates no entry in the accounts."""
    api = api_for(context)
    remarks = [_ACCOUNTS_STAY]
    rate = float(eur_per_usd.replace(",", "."))
    if rate == 0:
        raise ToolError("The exchange rate must be more than zero")
    instrument_id = await _instrument(api, ticker, "USD", True, remarks)
    data = UsdEventCreate(
        instrument_id=instrument_id,
        date=date.isoformat(),
        kind=kind,
        qty=quantity,
        gross_usd_cents=parse_cents(gross_usd),
        net_usd_cents=parse_cents(net_usd),
        fx_eur_per_usd=rate,
    )
    event = await api.post(models.UsdEvent, "/usd-events", data, refuse_repeated=not another_one)
    return RecordedUsdEvent(
        id=event.id,
        kind=event.kind,
        ticker=ticker.strip().upper(),
        date=event.date,
        quantity=quantity,
        gross_usd=units(event.gross_usd_cents),
        net_usd=units(event.net_usd_cents),
        eur_per_usd=str(event.fx_eur_per_usd),
        net_in_eur=units(euro_net_cents(event)),
        remarks=remarks,
    )


_PROBLEMS = {
    "too_large": "The file is too large: 10 MB at most",
    "not_pdf": "The file is not a PDF",
    "unreadable": "The PDF cannot be read: it is damaged, or protected with a password",
    "no_reader": "The programs that read PDFs are not installed where Patrimônio runs",
    "missing": "Not found in the payslip: {fields}",
    "several": "The payslip has more than one possible value for: {fields}",
    "contradiction": "The values of the payslip do not add up: {fields}",
    "no_person": "The payslip does not say clearly whose it is: ask the user for it",
    "no_month": "The payslip does not say its month clearly: ask the user for it",
}
_FIELDS = {
    "gross_cents": "gross salary",
    "net_before_taxes_cents": "net before PAS",
    "net_taxable_cents": "net taxable income",
    "withholding_rate": "PAS rate",
}


def _read_file(file: str) -> bytes:
    path = Path(file).expanduser()
    if not path.is_absolute() or path.suffix.lower() != ".pdf":
        raise ToolError("Give the absolute path of a file that ends in .pdf")
    try:
        with path.open("rb") as opened:
            return opened.read(MAX_BYTES + 1)  # one more than allowed, for the API to refuse it
    except OSError as exc:
        raise ToolError(f"There is no file that can be read at {path}") from exc


async def upload_payslip(
    context: Context,
    file: Annotated[
        str,
        Field(
            description="The absolute path of the PDF, in the computer where Patrimônio runs. "
            "Do not open the file: it is private, and only its path is needed."
        ),
    ],
    person: Annotated[
        str | None,
        Field(description="As in list_people; only if the payslip does not name them clearly"),
    ] = None,
    month: Annotated[
        Month | None, Field(description="YYYY-MM; only if the payslip does not say it clearly")
    ] = None,
) -> UploadedPayslip:
    """Update the salary and the PAS rate of a person with their French payslip. The answer does
    not have the amounts: the user can check them in the settings of Patrimônio."""
    api = api_for(context)
    people = await all_people(api)
    chosen = find_person(person, people).id if person else None
    pdf = await asyncio.to_thread(_read_file, file)
    reading = await api.post_pdf(
        models.PayslipReading,
        "/payslips",
        pdf,
        person_id=chosen,
        period=month,
        refuse_repeated=True,
    )
    if reading.problem or reading.period is None:
        problem = reading.problem or models.PayslipProblem(reason="no_month")
        fields = ", ".join(_FIELDS[field] for field in problem.fields)
        raise ToolError(f"{_PROBLEMS[problem.reason].format(fields=fields)}. Nothing was changed")
    name = next(p.name for p in people if p.id == reading.person_id)
    return UploadedPayslip(person=name, month=reading.period)
