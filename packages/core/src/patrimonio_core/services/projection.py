from collections import defaultdict
from decimal import Decimal

from patrimonio_core.models import TIERS, MonthProjection, Txn
from patrimonio_core.periods import current_period, next_period, shift_period
from patrimonio_core.services.accounts import list_accounts
from patrimonio_core.services.balances import balance, counts_toward_totals
from patrimonio_core.services.recurring import posted_count
from patrimonio_core.storage import Storage


def project(storage: Storage, months: int = 24) -> list[MonthProjection]:
    """
    Forward net-worth projection.

    Starts from what is recorded up to the end of the current month. For each later one:
    - Compound each account by its expected annual yield (monthly rate).
    - Add the entries already recorded in it, and the opening of accounts that open in it.
    - Apply the recurring rules not posted nor skipped for it (installments stop when
      exhausted).
    """
    accounts = list_accounts(storage)
    this_period = current_period()
    current = {a.id: balance(a.id, storage, as_of_period=this_period) for a in accounts}
    tier_map = {a.id: a.tier for a in accounts if counts_toward_totals(a)}
    rules = [r for r in storage.recurring_rules.all() if r.active]

    # Remaining posts per installment rule (None = fixed/infinite)
    remaining: dict[int, int | None] = {}
    for rule in rules:
        if rule.kind == "installment" and rule.installments is not None:
            remaining[rule.id] = max(0, rule.installments - posted_count(rule.id, storage))
        else:
            remaining[rule.id] = None

    yields: dict[int, Decimal] = {
        ey.account_id: Decimal(str(ey.annual_rate)) for ey in storage.expected_yields.all()
    }

    recorded: dict[str, list[Txn]] = defaultdict(list)
    last_period = shift_period(this_period, months)
    for txn in storage.txns.between(f"{next_period(this_period)}-01", f"{last_period}-31"):
        recorded[txn.date[:7]].append(txn)
    acted_on = {(event.rule_id, event.period) for event in storage.recurring_events.all()}

    def move(source: int | None, target: int | None, amount_cents: int) -> None:
        if source is not None and source in current:
            current[source] -= amount_cents
        if target is not None and target in current:
            current[target] += amount_cents

    period = this_period
    result: list[MonthProjection] = []

    for _ in range(months):
        period = next_period(period)

        # Apply yield (monthly compounding)
        for account_id, annual_rate in yields.items():
            if account_id in current:
                monthly = annual_rate / 12
                current[account_id] = int(Decimal(current[account_id]) * (1 + monthly))

        for account in accounts:
            if account.opening_date[:7] == period:
                current[account.id] += account.opening_cents
        for txn in recorded[period]:
            move(txn.from_account, txn.to_account, txn.amount_cents)

        # Apply recurring cash flows
        for rule in rules:
            if (rule.id, period) in acted_on:
                continue  # its entry, if any, is among the recorded ones
            rem = remaining.get(rule.id)
            if rem is not None and rem <= 0:
                continue  # installment exhausted

            move(rule.from_account, rule.to_account, rule.amount_cents)

            if rem is not None:
                remaining[rule.id] = rem - 1

        # Snapshot tier totals
        tier_totals: dict[str, int] = dict.fromkeys(TIERS, 0)
        for account_id, bal in current.items():
            tier = tier_map.get(account_id)
            if tier:
                tier_totals[tier] = tier_totals.get(tier, 0) + bal

        result.append(
            MonthProjection(
                period=period,
                balances=dict(current),
                tier_totals=dict(tier_totals),
                grand_total=sum(tier_totals.values()),
            )
        )

    return result
