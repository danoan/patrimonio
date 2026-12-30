"""Expected net worth over the coming months. The overview explains it to users
(templates/partials/_projection_help.html): change both together."""

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from statistics import variance

from patrimonio_core.models import (
    TIERS,
    Account,
    IrregularMoney,
    MonthProjection,
    Projection,
    ProjectionChange,
    RecurringRule,
    Txn,
)
from patrimonio_core.periods import current_period, next_period, periods_between, shift_period
from patrimonio_core.services.accounts import list_accounts
from patrimonio_core.services.balances import balance, counts_toward_totals
from patrimonio_core.services.division import exceptional_tag
from patrimonio_core.services.recurring import posted_count
from patrimonio_core.storage import Storage
from patrimonio_core.tags import split_tags

PAST_MONTHS = 12
RETURN_MARGIN = Decimal("0.5")  # of each return, less when cautious and more when optimistic

Flows = Counter[int]  # account id → cents that came in, minus those that went out


def _add(flows: Flows, moved: Txn | RecurringRule) -> None:
    if moved.from_account is not None:
        flows[moved.from_account] -= moved.amount_cents
    if moved.to_account is not None:
        flows[moved.to_account] += moved.amount_cents


@dataclass(frozen=True)
class _Irregular:
    """What moved without a rule in past months, in the accounts that count toward the totals."""

    periods: list[str]
    by_account: Flows
    monthly_nets: list[int]
    in_cents: int
    out_cents: int

    def flows(self, month: int) -> Flows:
        """The average of a month, counted from 1. Its rounding does not add up over the months."""
        count = len(self.periods)
        return Counter(
            {
                account_id: round(Decimal(total * month) / count)
                - round(Decimal(total * (month - 1)) / count)
                for account_id, total in self.by_account.items()
            }
        )

    def spread_cents(self, months: int) -> int:
        """How far from the average the sum of that many months may be: each of them varies, and
        the average itself is less certain the fewer months it comes from."""
        count = len(self.periods)
        if count < 2:
            return 0
        varies = variance([Decimal(net) for net in self.monthly_nets])
        return round((varies * (months + Decimal(months**2) / count)).sqrt())


def _irregular_money(storage: Storage, counted: Iterable[int], tag: str | None) -> _Irregular:
    ids = set(counted)
    this_period = current_period()
    first, last = shift_period(this_period, -PAST_MONTHS), shift_period(this_period, -1)
    txns = storage.txns.between(f"{first}-01", f"{last}-31")
    periods = periods_between(min(txn.date[:7] for txn in txns), last) if txns else []

    by_account: Flows = Counter()
    nets = Counter(dict.fromkeys(periods, 0))
    came_in = went_out = 0
    for txn in txns:
        if txn.recurring_id is not None or (tag and tag in split_tags(txn.tags)):
            continue
        _add(by_account, txn)
        enters, leaves = txn.to_account in ids, txn.from_account in ids
        if enters and not leaves:
            came_in += txn.amount_cents
            nets[txn.date[:7]] += txn.amount_cents
        elif leaves and not enters:
            went_out += txn.amount_cents
            nets[txn.date[:7]] -= txn.amount_cents
    return _Irregular(
        periods=periods,
        by_account=Counter({key: cents for key, cents in by_account.items() if key in ids}),
        monthly_nets=list(nets.values()),
        in_cents=came_in,
        out_cents=went_out,
    )


def _rule_flows(storage: Storage, periods: list[str]) -> dict[str, Flows]:
    """What the active rules move in each month, unless they were posted or skipped for it."""
    acted_on = {(event.rule_id, event.period) for event in storage.recurring_events.all()}
    flows: dict[str, Flows] = defaultdict(Counter)
    for rule in storage.recurring_rules.all():
        if not rule.active:
            continue
        due = [
            period
            for period in periods
            if (rule.start_period or period) <= period <= (rule.end_period or period)
            and (rule.id, period) not in acted_on
        ]
        if rule.kind == "installment" and rule.installments is not None:
            due = due[: max(0, rule.installments - posted_count(rule.id, storage))]
        for period in due:
            _add(flows[period], rule)
    return flows


def _recorded_flows(
    storage: Storage, accounts: list[Account], periods: list[str]
) -> dict[str, Flows]:
    """The entries dated in later months, and the opening of the accounts that open in them."""
    flows: dict[str, Flows] = defaultdict(Counter)
    if not periods:
        return flows
    for txn in storage.txns.between(f"{periods[0]}-01", f"{periods[-1]}-31"):
        _add(flows[txn.date[:7]], txn)
    for account in accounts:
        if account.opening_date[:7] in periods:
            flows[account.opening_date[:7]][account.id] += account.opening_cents
    return flows


def _balances(
    start: Mapping[int, int],
    flows: list[Flows],
    yields: Mapping[int, Decimal],
    times: Decimal = Decimal(1),
) -> tuple[list[dict[int, int]], Flows]:
    """The balances at the end of each month, with that many times each return, and the returns."""
    current = dict(start)
    returns: Flows = Counter()
    months: list[dict[int, int]] = []
    for month in flows:
        # Returns are over the balance of the month before. A debt does not have any.
        earned = {
            account_id: int(max(0, current[account_id]) * rate * times / 12)
            for account_id, rate in yields.items()
            if account_id in current
        }
        returns.update(earned)
        current = {
            account_id: cents + month[account_id] + earned.get(account_id, 0)
            for account_id, cents in current.items()
        }
        months.append(current)
    return months, returns


def project(storage: Storage, months: int = 24) -> Projection:
    """
    Forward net-worth projection.

    Starts from what is recorded up to the end of the current month. Each later one adds:
    - the expected return of each account, a twelfth of the yearly one;
    - the entries already recorded in it, and the opening of accounts that open in it;
    - the recurring rules that are due in it and were neither posted nor skipped;
    - irregular money: the average of what moved without a rule in past months.

    The cautious and the optimistic totals are around that, by how much the irregular money
    varied and by a margin of each return.
    """
    accounts = list_accounts(storage)
    tiers = {a.id: a.tier for a in accounts if counts_toward_totals(a)}
    this_period = current_period()
    start = {a.id: balance(a.id, storage, as_of_period=this_period) for a in accounts}
    periods = periods_between(next_period(this_period), shift_period(this_period, months))

    tag = exceptional_tag(storage)
    irregular = _irregular_money(storage, tiers, tag)
    rules = _rule_flows(storage, periods)
    recorded = _recorded_flows(storage, accounts, periods)
    averages = [irregular.flows(month) for month in range(1, months + 1)]
    flows: list[Flows] = []
    for period, average in zip(periods, averages, strict=True):
        flow: Flows = Counter()
        for part in (rules[period], recorded[period], average):
            flow.update(part)  # adds, also what is negative
        flows.append(flow)
    yields = {y.account_id: Decimal(str(y.annual_rate)) for y in storage.expected_yields.all()}

    def total(amounts: Mapping[int, int]) -> int:
        return sum(cents for account_id, cents in amounts.items() if account_id in tiers)

    expected, returns = _balances(start, flows, yields)
    cautious, _ = _balances(start, flows, yields, 1 - RETURN_MARGIN)
    optimistic, _ = _balances(start, flows, yields, 1 + RETURN_MARGIN)

    result: list[MonthProjection] = []
    for i, period in enumerate(periods):
        tier_totals: dict[str, int] = dict.fromkeys(TIERS, 0)
        for account_id, tier in tiers.items():
            tier_totals[tier] += expected[i][account_id]
        spread = irregular.spread_cents(i + 1)
        result.append(
            MonthProjection(
                period=period,
                balances=expected[i],
                tier_totals=tier_totals,
                grand_total=sum(tier_totals.values()),
                cautious_total=total(cautious[i]) - spread,
                optimistic_total=total(optimistic[i]) + spread,
            )
        )

    count = len(irregular.periods) or 1
    return Projection(
        starting_total=total(start),
        months=result,
        change=ProjectionChange(
            rules_cents=sum(total(rules[period]) for period in periods),
            irregular_cents=sum(total(average) for average in averages),
            returns_cents=total(returns),
            recorded_cents=sum(total(recorded[period]) for period in periods),
        ),
        irregular=IrregularMoney(
            first_period=irregular.periods[0] if irregular.periods else None,
            last_period=irregular.periods[-1] if irregular.periods else None,
            monthly_in_cents=round(Decimal(irregular.in_cents) / count),
            monthly_out_cents=round(Decimal(irregular.out_cents) / count),
            exceptional_tag=tag,
        ),
    )
