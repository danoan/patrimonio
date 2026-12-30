"""What the tools take and give.

Amounts are text in units of their currency, never cents nor floats. Accounts go by their names.
"""

from decimal import Decimal
from typing import Annotated, Literal, Self, cast

from pydantic import BaseModel, Field

from patrimonio_core import models

Amount = Annotated[
    str,
    Field(
        pattern=r"^\d{1,12}([.,]\d{1,2})?$",
        description="In units, without thousands separators or symbols: 1234.56",
    ),
]
Tag = Annotated[str, Field(pattern=r"^[^,]*[^,\s][^,]*$")]
Month = Annotated[str, Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="A month, as YYYY-MM")]


def units(cents: int) -> str:
    return f"{Decimal(cents) / 100:.2f}"


class Accounts:
    """The accounts by id. `None` is outside of the household."""

    def __init__(self, accounts: list[models.Account]) -> None:
        self._by_id = {account.id: account for account in accounts}

    def name(self, account_id: int | None) -> str | None:
        return None if account_id is None else self._by_id[account_id].name

    def currency(self, *account_ids: int | None) -> str:
        """Of the first of them that is an account. A rule being edited may have none."""
        return next((self._by_id[i].currency for i in account_ids if i is not None), "EUR")


class Entry(BaseModel):
    id: int
    date: str
    description: str | None
    category: str | None
    tags: list[str]
    amount: str
    currency: str
    from_account: str | None = Field(description="null: the money came from outside")
    to_account: str | None = Field(description="null: the money went outside")
    is_expense: bool = Field(description="Whether it has the tag that marks expenses")
    waiting_since: str | None = Field(description="Its date, if it is still to be resolved")

    @classmethod
    def of(cls, txn: models.Txn, accounts: Accounts, expense_tag: str | None) -> Self:
        tags = [tag.strip() for tag in (txn.tags or "").split(",") if tag.strip()]
        resolved = txn.resolved_txn_id is not None or bool(txn.resolution_note)
        return cls(
            id=txn.id,
            date=txn.date,
            description=txn.comment,
            category=txn.category or None,
            tags=tags,
            amount=units(txn.amount_cents),
            currency=accounts.currency(txn.from_account, txn.to_account),
            from_account=accounts.name(txn.from_account),
            to_account=accounts.name(txn.to_account),
            is_expense=expense_tag in tags,
            waiting_since=txn.date if txn.needs_resolution and not resolved else None,
        )


class Note(BaseModel):
    written_at: str
    text: str


class EntryInFull(Entry):
    notes: list[Note] = Field(description="Newest first")
    resolution_note: str | None
    resolved_by: Entry | None = Field(description="The entry that resolved it")
    recurring_rule: str | None = Field(description="The rule it was posted from")
    created_by_agent: str | None = Field(description="null: it was not created by an agent")
    created_at: str


class FoundEntries(BaseModel):
    total: int = Field(description="How many match, those not in this page included")
    page: int
    total_pages: int
    entries: list[Entry] = Field(description="Newest first")


class People(BaseModel):
    names: list[str]


class Rule(BaseModel):
    id: int
    description: str
    kind: Literal["fixed", "installment"]
    direction: Literal["comes in", "goes out", "between accounts"]
    amount: str
    currency: str
    from_account: str | None
    to_account: str | None
    category: str | None
    tags: str | None
    day_of_month: int
    first_month: str | None
    last_month: str | None
    notes: str | None
    status_in_month: Literal["pending", "posted", "skipped", "not due"]
    installments_left: int | None
    amount_left: str | None = Field(description="What all the installments left add up to")

    @classmethod
    def of(
        cls, rule: models.RecurringRule, overview: models.RecurringOverview, accounts: Accounts
    ) -> Self:
        status = overview.handled.get(
            rule.id, "pending" if rule.id in overview.pending_ids else "not due"
        )
        left = overview.left.get(rule.id)
        inside = rule.from_account is not None and rule.to_account is not None
        return cls(
            id=rule.id,
            description=rule.description,
            kind=cast(Literal["fixed", "installment"], rule.kind),
            direction="between accounts"
            if inside
            else "comes in"
            if rule.from_account is None
            else "goes out",
            amount=units(rule.amount_cents),
            currency=accounts.currency(rule.from_account, rule.to_account),
            from_account=accounts.name(rule.from_account),
            to_account=accounts.name(rule.to_account),
            category=rule.category,
            tags=rule.tags,
            day_of_month=rule.day_of_month,
            first_month=rule.start_period,
            last_month=rule.end_period,
            notes=rule.notes,
            status_in_month=cast(Literal["pending", "posted", "skipped", "not due"], status),
            installments_left=left,
            amount_left=None if left is None else units(left * rule.amount_cents),
        )


class Rules(BaseModel):
    month: str
    rules: list[Rule]


class MissingRule(BaseModel):
    """A rule not posted nor skipped yet, so that its entry does not exist."""

    month: str
    rule_id: int
    description: str
    amount: str
    currency: str

    @classmethod
    def of(cls, pending: models.PendingRule, accounts: Accounts) -> Self:
        rule = pending.rule
        return cls(
            month=pending.period,
            rule_id=rule.id,
            description=rule.description,
            amount=units(rule.amount_cents),
            currency=accounts.currency(rule.from_account, rule.to_account),
        )


class Totals(BaseModel):
    currency: str
    expenses: str = Field(description="Entries with the tag that marks expenses")
    other_money_out: str = Field(description="What went outside without that tag")
    other_money_in: str = Field(description="What came from outside without that tag")
    entries: int

    @classmethod
    def of(cls, totals: models.EntryTotals) -> Self:
        return cls(
            currency=totals.currency,
            expenses=units(totals.expenses_cents),
            other_money_out=units(totals.other_out_cents),
            other_money_in=units(totals.other_in_cents),
            entries=totals.entries,
        )


class GroupTotals(Totals):
    group: str | None = Field(description="null: the entries without a category or tag")

    @classmethod
    def in_group(cls, totals: models.EntryTotals) -> Self:
        return cls(group=totals.group, **Totals.of(totals).model_dump())


class Summary(BaseModel):
    expense_tag: str | None
    totals: list[Totals] = Field(description="One per currency")
    groups: list[GroupTotals]
    not_posted_yet: list[MissingRule] = Field(
        description="Rules pending in these dates, which are not in the totals"
    )


class Share(BaseModel):
    name: str
    net_income: str
    income_is_estimate: bool = Field(
        description="There is no payslip of this month: the closest salary known is used"
    )
    contribution: str
    personal_money: str = Field(description="What is left after contributing")


class SplitOfMonth(BaseModel):
    month: str
    currency: str
    expense_tag: str | None = Field(description="null: none was chosen, so nothing is an expense")
    expenses: str
    people: list[Share]
    not_posted_yet: list[MissingRule] = Field(
        description="Expenses still pending in this month, which are not counted"
    )


class Balance(BaseModel):
    account: str
    code: str
    type: str
    currency: str
    balance: str = Field(description="As of today")
    with_later_entries: str | None = Field(
        description="The balance once the entries dated after today count, if there are any"
    )
    valued_in: str | None = Field(
        description="The month of the valuation that the balance comes from, if it does"
    )


class Balances(BaseModel):
    accounts: list[Balance]


class CreatedEntry(BaseModel):
    entry: Entry
    remarks: list[str]


class UpdatedEntry(BaseModel):
    before: Entry
    entry: Entry
    remarks: list[str]


class CreatedRule(BaseModel):
    rule: Rule
    remarks: list[str]


class UpdatedRule(BaseModel):
    before: Rule
    rule: Rule
    remarks: list[str]


class AddedNote(Note):
    entry_id: int


class RuleToPost(BaseModel):
    rule_id: int = Field(description="As in list_recurring_rules")
    amount: Amount | None = Field(
        default=None, description="Only for this month, if it is not the one of the rule: 1234.56"
    )


class PostedRules(BaseModel):
    month: str
    entries: list[Entry]


class RecordedTrade(BaseModel):
    id: int
    kind: str
    ticker: str
    date: str
    quantity: int
    price: str
    order_costs: str
    realized_gain: str | None = Field(description="Of a sale, after its costs")
    tax_to_reserve: str | None = Field(description="Of a sale: the flat tax on the gain")
    currency: str
    remarks: list[str]


class RecordedUsdEvent(BaseModel):
    id: int
    kind: str
    ticker: str
    date: str
    quantity: int
    gross_usd: str
    net_usd: str
    eur_per_usd: str
    net_in_eur: str
    remarks: list[str]


class UploadedPayslip(BaseModel):
    """Without its amounts, as no tool gives gross salaries or tax rates."""

    person: str
    month: str
