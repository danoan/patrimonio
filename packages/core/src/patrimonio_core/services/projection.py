from decimal import Decimal

from patrimonio_core.models import TIERS, MonthProjection
from patrimonio_core.periods import current_period, next_period
from patrimonio_core.services.accounts import list_accounts
from patrimonio_core.services.balances import balance, counts_toward_totals
from patrimonio_core.services.recurring import posted_count
from patrimonio_core.storage import Storage


def project(storage: Storage, months: int = 24) -> list[MonthProjection]:
    """
    Forward net-worth projection.

    For each future month:
    - Apply recurring rule cash flows (installments stop when exhausted).
    - Compound each account by its expected annual yield (monthly rate).
    """
    accounts = list_accounts(storage)
    current = {a.id: balance(a.id, storage) for a in accounts}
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

    period = current_period()
    result: list[MonthProjection] = []

    for _ in range(months):
        period = next_period(period)

        # Apply yield (monthly compounding)
        for account_id, annual_rate in yields.items():
            if account_id in current:
                monthly = annual_rate / 12
                current[account_id] = int(Decimal(current[account_id]) * (1 + monthly))

        # Apply recurring cash flows
        for rule in rules:
            rem = remaining.get(rule.id)
            if rem is not None and rem <= 0:
                continue  # installment exhausted

            if rule.from_account is not None and rule.from_account in current:
                current[rule.from_account] -= rule.amount_cents
            if rule.to_account is not None and rule.to_account in current:
                current[rule.to_account] += rule.amount_cents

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
