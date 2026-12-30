"""Input schemas: what callers provide to create or change something.

`*Create` schemas carry a whole new entity. `*Update` schemas are partial: only the
fields that were explicitly set are applied (see `apply_update`).
"""

import re
from decimal import Decimal, InvalidOperation
from typing import Annotated, ClassVar, Self

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from patrimonio_core.models import ACCOUNT_TYPES, CATEGORY_GROUPS, CURRENCIES, TIERS


def _one_of(name: str, allowed: tuple[str, ...]) -> AfterValidator:
    def check(value: str) -> str:
        if value not in allowed:
            raise ValueError(f"{name} must be one of {', '.join(allowed)}")
        return value

    return AfterValidator(check)


def _required(value: str) -> str:
    if not value.strip():
        raise ValueError("a value is required")
    return value


def _blank_to_none(value: object) -> object:
    return None if value == "" else value


def _normalize_period(value: str) -> str:
    """Accept 'YYYY-MM' plus the forms browsers without a month picker let users type
    ('MM/YYYY', 'DD/MM/YYYY'); always return 'YYYY-MM'."""
    v = value.strip()
    if re.fullmatch(r"\d{4}-\d{2}", v):
        year, month = v.split("-")
    elif m := re.fullmatch(r"(?:\d{1,2}/)?(\d{1,2})/(\d{4})", v):
        month, year = m.group(1), m.group(2)
    else:
        raise ValueError("period must be YYYY-MM")
    if not 1 <= int(month) <= 12:
        raise ValueError("period month must be between 01 and 12")
    return f"{year}-{int(month):02d}"


def _rate_string(value: str) -> str:
    normalized = value.strip().replace(",", ".")
    try:
        rate = Decimal(normalized)
    except InvalidOperation as exc:
        raise ValueError("rate must be a number") from exc
    if not (rate.is_finite() and 0 <= rate <= 1):
        raise ValueError("rate must be between 0 and 1")
    return normalized


def _positive(name: str) -> AfterValidator:
    def check(value: int) -> int:
        if value <= 0:
            raise ValueError(f"{name} must be positive")
        return value

    return AfterValidator(check)


def _not_negative(value: int) -> int:
    if value < 0:
        raise ValueError("amount must not be negative")
    return value


def _ticker(value: str) -> str:
    ticker = value.strip().upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9.\-]*", ticker):
        raise ValueError("ticker must have letters, digits, dots and hyphens only")
    return ticker


def _valid_day(value: int) -> int:
    if not 1 <= value <= 28:
        raise ValueError("day_of_month must be between 1 and 28")
    return value


RequiredText = Annotated[str, AfterValidator(_required)]
OptionalText = Annotated[str | None, BeforeValidator(_blank_to_none)]
Period = Annotated[str, AfterValidator(_normalize_period)]
PositiveCents = Annotated[int, _positive("amount_cents")]
NonNegativeCents = Annotated[int, AfterValidator(_not_negative)]
DayOfMonth = Annotated[int, AfterValidator(_valid_day)]
Tier = Annotated[str, _one_of("tier", TIERS)]
AccountType = Annotated[str, _one_of("account_type", ACCOUNT_TYPES)]
Currency = Annotated[str, _one_of("currency", CURRENCIES)]
RuleKind = Annotated[str, _one_of("kind", ("fixed", "installment"))]
TradeKind = Annotated[str, _one_of("kind", ("buy", "sell"))]
Ticker = Annotated[str, AfterValidator(_ticker)]
UsdEventKind = Annotated[str, _one_of("kind", ("vesting", "sale"))]


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Update(_Input):
    """Partial change. A field may be set to None only if it is listed as clearable."""

    clearable: ClassVar[frozenset[str]] = frozenset()

    @model_validator(mode="after")
    def _only_clearable_fields_are_none(self) -> Self:
        for field in self.model_fields_set - self.clearable:
            if getattr(self, field) is None:
                raise ValueError(f"{field} is required")
        return self


def apply_update[T: BaseModel](entity: T, changes: _Update) -> T:
    return entity.model_copy(update=changes.model_dump(exclude_unset=True))


class AccountCreate(_Input):
    code: str
    name: str
    tier: Tier
    account_type: AccountType = "checking"
    currency: Currency = "EUR"
    opening_cents: int = 0
    opening_date: RequiredText


class AccountUpdate(_Update):
    name: RequiredText | None = None
    tier: Tier | None = None
    account_type: AccountType | None = None
    currency: Currency | None = None
    opening_cents: int | None = None
    opening_date: RequiredText | None = None


class AccountValuationCreate(_Input):
    period: Period
    balance_cents: NonNegativeCents


class TxnCreate(_Input):
    date: RequiredText
    from_account: int | None = None
    to_account: int | None = None
    amount_cents: PositiveCents
    category: OptionalText = None
    comment: OptionalText = None
    tags: OptionalText = None
    needs_resolution: bool = False

    @model_validator(mode="after")
    def _at_least_one_account(self) -> Self:
        if self.from_account is None and self.to_account is None:
            raise ValueError("at least one of from_account or to_account must be set")
        return self


class TxnUpdate(_Update):
    clearable: ClassVar[frozenset[str]] = frozenset(
        {"from_account", "to_account", "category", "comment", "tags"}
    )

    date: RequiredText | None = None
    from_account: int | None = None
    to_account: int | None = None
    amount_cents: PositiveCents | None = None
    category: OptionalText = None
    comment: OptionalText = None
    tags: OptionalText = None
    needs_resolution: bool | None = None


class TxnResolution(_Input):
    resolved_txn_id: int | None = None
    resolution_note: OptionalText = None


class TxnNoteCreate(_Input):
    text: str


class RecurringRuleCreate(_Input):
    kind: RuleKind
    description: RequiredText
    from_account: int | None = None
    to_account: int | None = None
    amount_cents: PositiveCents
    category: OptionalText = None
    day_of_month: DayOfMonth = 1
    start_period: Period | None = None
    end_period: Period | None = None
    installments: int | None = None
    notes: OptionalText = None
    tags: OptionalText = None

    @model_validator(mode="after")
    def _end_not_before_start(self) -> Self:
        if self.start_period and self.end_period and self.end_period < self.start_period:
            raise ValueError("end_period must not be before start_period")
        return self


class RecurringRuleUpdate(_Update):
    clearable: ClassVar[frozenset[str]] = frozenset(
        {"category", "from_account", "to_account", "notes", "tags"}
    )

    description: RequiredText | None = None
    category: OptionalText = None
    day_of_month: DayOfMonth | None = None
    amount_cents: PositiveCents | None = None
    from_account: int | None = None
    to_account: int | None = None
    notes: OptionalText = None
    tags: OptionalText = None


class PeriodInput(_Input):
    period: Period


class PostPendingInput(PeriodInput):
    """The pending rules to post, by id, each with its amount for that month. None: all of them."""

    amounts: dict[int, PositiveCents] | None = None


class InstrumentCreate(_Input):
    ticker: Ticker
    name: OptionalText = None
    currency: Currency = "EUR"


class TradeCreate(_Input):
    instrument_id: int
    kind: TradeKind
    date: RequiredText
    qty: Annotated[int, _positive("qty")]
    price_cents: int
    order_cost_cents: int = 0


class PriceInput(_Input):
    price_cents: int


class UsdEventCreate(_Input):
    instrument_id: int | None = None
    date: RequiredText
    kind: UsdEventKind
    qty: Annotated[int, _positive("qty")] | None = None
    gross_usd_cents: NonNegativeCents
    net_usd_cents: NonNegativeCents
    fx_eur_per_usd: Annotated[float, Field(allow_inf_nan=False)]


class UsdEventUpdate(_Update):
    instrument_id: int | None = None
    date: RequiredText | None = None
    kind: UsdEventKind | None = None
    qty: Annotated[int, _positive("qty")] | None = None
    gross_usd_cents: NonNegativeCents | None = None
    net_usd_cents: NonNegativeCents | None = None
    fx_eur_per_usd: Annotated[float, Field(allow_inf_nan=False)] | None = None


class PersonCreate(_Input):
    name: RequiredText
    gross_cents: int
    net_before_taxes_cents: int
    net_taxable_cents: int
    net_taxable_avg_cents: int
    withholding_rate: Annotated[float, Field(allow_inf_nan=False)]


class PersonUpdate(_Update):
    name: RequiredText | None = None
    gross_cents: int | None = None
    net_before_taxes_cents: int | None = None
    net_taxable_cents: int | None = None
    net_taxable_avg_cents: int | None = None
    withholding_rate: Annotated[float, Field(allow_inf_nan=False)] | None = None


class PayslipInput(_Input):
    """What a payslip says, once the user has checked it."""

    gross_cents: PositiveCents
    net_before_taxes_cents: PositiveCents
    net_taxable_cents: PositiveCents
    withholding_rate: Annotated[float, Field(ge=0, lt=1)]


class BracketInput(_Input):
    lower_cents: int
    upper_cents: int
    rate: float


class PfuInput(_Input):
    pfu: Annotated[str, AfterValidator(_rate_string)]


def _single_tag(value: str | None) -> str | None:
    value = (value or "").strip()
    if "," in value:  # what separates one tag from the next, so it would never match
        raise ValueError("a tag cannot contain a comma")
    return value or None


class FixedExpenseTagInput(_Input):
    tag: Annotated[str | None, AfterValidator(_single_tag)] = None


class ExceptionalTagInput(_Input):
    tag: Annotated[str | None, AfterValidator(_single_tag)] = None


class ExpectedYieldInput(_Input):
    annual_rate: Annotated[float, Field(ge=0, le=1)]


class CategoryGroupInput(_Input):
    category: RequiredText
    group: Annotated[str, _one_of("group", CATEGORY_GROUPS)]


class AgentCreate(_Input):
    name: RequiredText


class TokenInput(_Input):
    token: str
