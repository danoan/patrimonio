"""Whether money comes in, goes out, or moves between accounts of the household."""

from typing import Literal

from patrimonio_core.models import RecurringRule, Txn
from patrimonio_core.money import fmt_eur

type Flow = Literal["in", "out", "between"]

_SIGNS: dict[Flow, str] = {"in": "+", "out": "−", "between": ""}


def flow_of(movement: Txn | RecurringRule) -> Flow:
    if (movement.from_account is None) == (movement.to_account is None):
        return "between"
    return "in" if movement.from_account is None else "out"


def signed_eur(movement: Txn | RecurringRule) -> str:
    """The amount, which is always positive, with the sign of what it does to the household."""
    return _SIGNS[flow_of(movement)] + fmt_eur(movement.amount_cents)
