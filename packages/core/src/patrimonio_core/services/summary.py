"""What the entries add up to, and the words they are described with."""

from collections.abc import Callable, Iterable
from typing import Literal

from patrimonio_core.models import (
    AccountFlow,
    AccountFlows,
    EntrySummary,
    EntryTotals,
    PendingRule,
    RecurringRule,
    Txn,
    TxnFilter,
    WordsInUse,
    WordUse,
)
from patrimonio_core.periods import current_period, next_period, periods_between
from patrimonio_core.services.division import fixed_expense_tag, list_tags
from patrimonio_core.services.ledger import list_categories
from patrimonio_core.services.recurring import pending_for_period
from patrimonio_core.storage import Storage
from patrimonio_core.tags import split_tags

Grouping = Literal["category", "tag", "month", "account"]


def words_in_use(storage: Storage) -> WordsInUse:
    """The categories and tags of entries and rules, each with the entries that have it."""
    categories: dict[str, list[str]] = {name: [] for name in list_categories(storage)}
    tags: dict[str, list[str]] = {name: [] for name in list_tags(storage)}
    for txn in storage.txns.all():
        if txn.category:
            categories[txn.category].append(txn.date)
        for tag in split_tags(txn.tags):
            tags[tag].append(txn.date)

    def used(dates: dict[str, list[str]]) -> list[WordUse]:
        return [
            WordUse(word=word, entries=len(found), last_date=max(found, default=None))
            for word, found in dates.items()
        ]

    return WordsInUse(
        categories=used(categories), tags=used(tags), expense_tag=fixed_expense_tag(storage)
    )


def _account_of(txn: Txn) -> int:
    """The one that pays or, if it comes from outside, that receives. A rule may have neither."""
    return txn.from_account or txn.to_account or 0


def _groups_of(grouping: Grouping, codes: dict[int, str]) -> Callable[[Txn], Iterable[str | None]]:
    """The groups an entry is in: it has one category, but may have several tags."""
    match grouping:
        case "category":
            return lambda txn: [txn.category or None]
        case "tag":
            return lambda txn: split_tags(txn.tags) or [None]
        case "month":
            return lambda txn: [txn.date[:7]]
        case "account":
            return lambda txn: [codes.get(_account_of(txn))]


def _pending_rules(chosen: TxnFilter, storage: Storage) -> list[PendingRule]:
    """Of the months up to the next one, as later ones cannot be missing yet."""
    start, end = chosen.date_from, chosen.date_to
    last = min((end or "9999-12")[:7], next_period(current_period()))
    known = [rule.created_at[:7] for rule in storage.recurring_rules.all()]
    first = (start or min(known, default=last))[:7]

    def concerned(rule: RecurringRule, period: str) -> bool:
        day = f"{period}-{rule.day_of_month:02d}"
        return (
            (start or "") <= day <= (end or day)
            # Without a first month, it is not missing from the months before it was added.
            and (rule.start_period or rule.created_at[:7]) <= period
            and chosen.category in (None, rule.category)
            and (chosen.tag is None or chosen.tag in split_tags(rule.tags))
            and chosen.account_id in (None, rule.from_account, rule.to_account)
        )

    return [
        PendingRule(period=period, rule=rule)
        for period in periods_between(first, last)
        for rule in pending_for_period(period, storage)
        if concerned(rule, period)
    ]


def _matching(storage: Storage, chosen: TxnFilter | None) -> list[Txn]:
    """All of them, newest first, those to resolve included."""
    chosen = (chosen or TxnFilter()).model_copy(update={"pending": "include"})
    return storage.txns.matching(chosen, 0, storage.txns.count_matching(chosen))


def flows_by_account(storage: Storage, chosen: TxnFilter | None = None) -> list[AccountFlows]:
    """What the entries that match, those to resolve included, moved in each account.

    What moves between two accounts is in both. If an account is chosen, only that one is given:
    of the others, only what they exchanged with it would be known. The largest net comes first.
    """
    accounts = {account.id: account for account in storage.accounts.all()}
    only = chosen.account_id if chosen else None
    flows: dict[int, list[AccountFlow]] = {}
    for txn in _matching(storage, chosen):
        if txn.to_account is not None:
            flows.setdefault(txn.to_account, []).append(AccountFlow(txn=txn, direction="in"))
        if txn.from_account is not None:
            flows.setdefault(txn.from_account, []).append(AccountFlow(txn=txn, direction="out"))

    found: list[AccountFlows] = []
    for account_id, moved in flows.items():
        if only not in (None, account_id):
            continue
        into = sum(flow.txn.amount_cents for flow in moved if flow.direction == "in")
        out = sum(flow.txn.amount_cents for flow in moved if flow.direction == "out")
        found.append(
            AccountFlows(
                account_id=account_id,
                currency=accounts[account_id].currency,
                in_cents=into,
                out_cents=out,
                net_cents=into - out,
                flows=moved,
            )
        )
    return sorted(found, key=lambda account: account.net_cents, reverse=True)


def summarize(
    storage: Storage, chosen: TxnFilter | None = None, grouping: Grouping | None = None
) -> EntrySummary:
    """Totals of the entries that match, those to resolve included.

    An expense is an entry with the expenses tag, whatever its accounts, as in the split. Without
    it, what moves between two accounts of the household is neither spent nor received, and neither
    is what has no account. Currencies are never added to each other; without an account, it is EUR.
    """
    chosen = chosen or TxnFilter()
    expense_tag = fixed_expense_tag(storage)
    accounts = storage.accounts.all()
    currencies = {account.id: account.currency for account in accounts}
    codes = {account.id: account.code for account in accounts}
    groups_of = _groups_of(grouping, codes) if grouping else None
    totals: dict[str, EntryTotals] = {}
    groups: dict[tuple[str | None, str], EntryTotals] = {}

    def empty(group: str | None, currency: str) -> EntryTotals:
        return EntryTotals(
            group=group,
            currency=currency,
            expenses_cents=0,
            other_out_cents=0,
            other_in_cents=0,
            entries=0,
        )

    for txn in _matching(storage, chosen):
        if expense_tag is not None and expense_tag in split_tags(txn.tags):
            kind = "expenses_cents"
        elif txn.from_account == txn.to_account:  # neither
            continue
        elif txn.to_account is None:
            kind = "other_out_cents"
        elif txn.from_account is None:
            kind = "other_in_cents"
        else:
            continue
        currency = currencies.get(_account_of(txn), "EUR")
        added = [totals.setdefault(currency, empty(None, currency))]
        for group in groups_of(txn) if groups_of else ():
            added.append(groups.setdefault((group, currency), empty(group, currency)))
        for total in added:
            setattr(total, kind, getattr(total, kind) + txn.amount_cents)
            total.entries += 1

    return EntrySummary(
        expense_tag=expense_tag,
        totals=[totals[currency] for currency in sorted(totals)],
        groups=[groups[key] for key in sorted(groups, key=lambda key: (key[0] or "", key[1]))],
        pending_rules=_pending_rules(chosen, storage),
    )
