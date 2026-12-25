"""The tools that record something. The history has it under the name of the agent."""

import asyncio
from datetime import date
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
    TradeCreate,
    TxnCreate,
    UsdEventCreate,
)
from patrimonio_core.services.usd import euro_net_cents
from patrimonio_mcp_server.answers import (
    Accounts,
    Amount,
    CreatedEntry,
    Entry,
    Month,
    PostedRules,
    RecordedTrade,
    RecordedUsdEvent,
    RuleToPost,
    units,
)
from patrimonio_mcp_server.api import ApiClient
from patrimonio_mcp_server.lookup import (
    all_accounts,
    api_for,
    find_account,
    known_word,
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
        list[Annotated[str, Field(pattern=r"^[^,]*[^,\s][^,]*$")]],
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
        known = known_word(category, words.categories)
        if known is None:
            remarks.append(f"The category '{category}' is new.")
        category = known or category
    used_tags: list[str] = []
    for typed in tags:
        known = known_word(typed, words.tags)
        if known is None:
            remarks.append(f"The tag '{typed.strip()}' is new.")
        used_tags.append(known or typed.strip())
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
