"""Two years in the life of an invented couple, to try the application without real data.

The last month is the current one, whenever this runs. Everything goes through the services, so
the data follows the same rules as what is typed in the application.
"""

import random
from datetime import date

from patrimonio_core.models import ExpectedYield, PayslipAmounts, PayslipReading, Txn
from patrimonio_core.periods import current_period, periods_between, shift_period
from patrimonio_core.schemas import (
    AccountCreate,
    AccountValuationCreate,
    CategoryGroupInput,
    ExceptionalTagInput,
    FixedExpenseTagInput,
    InstrumentCreate,
    PersonCreate,
    RecurringRuleCreate,
    TradeCreate,
    TxnCreate,
    UsdEventCreate,
)
from patrimonio_core.services import (
    accounts,
    balances,
    category_groups,
    division,
    household,
    income_tax,
    ledger,
    payslips,
    people,
    recurring,
    stocks,
    usd,
    valuations,
)
from patrimonio_core.storage import Storage

MONTHS = 24
FIXED = "fixed"  # the tag of the costs the couple splits
INTEREST = "interest"

# code, name, tier, type, opening balance
_ACCOUNTS = (
    ("JOINT", "Joint account", "immediate", "checking", 1_800_00),
    ("CC-ALICE", "Alice's current account", "immediate", "checking", 3_300_00),
    ("CC-BRUNO", "Bruno's current account", "immediate", "checking", 2_900_00),
    ("LIVRET-A", "Alice's Livret A", "immediate", "savings", 6_000_00),
    ("LDDS", "Bruno's LDDS", "immediate", "savings", 3_200_00),
    ("HOLIDAYS", "Holidays", "allocated", "savings", 1_500_00),
    ("AV", "Alice's assurance-vie", "deferred", "variable", 8_000_00),
    ("PEA", "Bruno's PEA", "deferred", "variable", 5_000_00),
)

_YIELDS = {"LIVRET-A": 0.017, "LDDS": 0.017, "AV": 0.03, "PEA": 0.05}


class _Example:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage
        self.random = random.Random(2)  # the same choices every time
        self.today = date.today()
        self.this_month = current_period()
        self.months = periods_between(shift_period(self.this_month, 1 - MONTHS), self.this_month)
        self.past_months = self.months[:-1]
        self.ids: dict[str, int] = {}

    # --- Shortcuts ---

    def post(
        self,
        day: str,
        cents: int,
        comment: str,
        category: str,
        *,
        source: str | None = None,
        target: str | None = None,
        track: bool = False,
        tags: str | None = None,
    ) -> Txn | None:
        """Add a transaction, unless its day has not come yet."""
        if day > self.today.isoformat():
            return None
        data = TxnCreate(
            date=day,
            from_account=self.ids[source] if source else None,
            to_account=self.ids[target] if target else None,
            amount_cents=cents,
            category=category,
            comment=comment,
            needs_resolution=track,
            tags=tags,
        )
        return ledger.create_txn(data, self.storage)

    def rule(
        self,
        description: str,
        cents: int,
        day: int,
        category: str,
        *,
        source: str | None = None,
        target: str | None = None,
        first: int = 0,
        last: int | None = None,
        installments: int | None = None,
        tags: str | None = None,
        notes: str | None = None,
    ) -> None:
        """Add a recurring rule, and post its past months. `first` and `last` count months
        from the start of the example."""
        data = RecurringRuleCreate(
            kind="installment" if installments else "fixed",
            description=description,
            from_account=self.ids[source] if source else None,
            to_account=self.ids[target] if target else None,
            amount_cents=cents,
            category=category,
            day_of_month=day,
            start_period=self.months[first],
            end_period=self.months[last] if last is not None else None,
            installments=installments,
            notes=notes,
            tags=tags,
        )
        rule = recurring.create_rule(data, self.storage)
        recurring.backfill_past_periods(rule.id, self.storage)

    # --- The household ---

    def add_household(self) -> None:
        for name, gross, net_before_pas, taxable, average, rate in (
            ("Alice", 4_200_00, 3_280_00, 3_390_00, 3_350_00, 0.083),
            ("Bruno", 3_100_00, 2_420_00, 2_500_00, 2_460_00, 0.041),
        ):
            person = PersonCreate(
                name=name,
                gross_cents=gross,
                net_before_taxes_cents=net_before_pas,
                net_taxable_cents=taxable,
                net_taxable_avg_cents=average,
                withholding_rate=rate,
            )
            added = people.create_person(person, self.storage)
            for month in self.past_months[-12:]:
                raised = month[:4] == self.this_month[:4]  # every January
                amounts = PayslipAmounts(
                    gross_cents=gross if raised else gross - 80_00,
                    net_before_taxes_cents=net_before_pas if raised else net_before_pas - 60_00,
                    net_taxable_cents=taxable if raised else taxable - 65_00,
                    withholding_rate=rate,
                )
                reading = PayslipReading(amounts=amounts, period=month)
                payslips.record_payslip(reading, self.storage, added.id)
        household.set_fixed_expense_tag(FixedExpenseTagInput(tag=FIXED), self.storage)
        household.set_exceptional_tag(ExceptionalTagInput(tag=INTEREST), self.storage)
        income_tax.seed_default_brackets(self.storage)

    def add_accounts(self) -> None:
        for code, name, tier, account_type, opening_cents in _ACCOUNTS:
            data = AccountCreate(
                code=code,
                name=name,
                tier=tier,
                account_type=account_type,
                opening_cents=opening_cents,
                opening_date=f"{self.months[0]}-01",
            )
            self.ids[code] = accounts.create_account(data, self.storage).id
        for code, rate in _YIELDS.items():
            expected = ExpectedYield(account_id=self.ids[code], annual_rate=rate)
            self.storage.expected_yields.save(expected)

    def add_rules(self) -> None:
        alice, bruno = (p.net_income_cents for p in division.person_net_incomes(self.storage))
        year = 12  # what changed after the first one ends before, and starts again from, here
        rule = self.rule
        rule("Alice's salary", alice - 130_00, 28, "Salary", target="CC-ALICE", last=year - 1)
        rule("Alice's salary", alice, 28, "Salary", target="CC-ALICE", first=year)
        rule("Bruno's salary", bruno, 28, "Salary", target="CC-BRUNO")
        rule("Alice's share", 1_170_00, 2, "Transfer", source="CC-ALICE", target="JOINT")
        rule("Bruno's share", 910_00, 2, "Transfer", source="CC-BRUNO", target="JOINT")

        old, new = 1_150_00, 1_180_00
        rule("Rent", old, 5, "Housing", source="JOINT", last=year - 1, tags=FIXED)
        rule("Rent", new, 5, "Housing", source="JOINT", first=year, tags=FIXED,
             notes="Raised once a year, on the anniversary of the lease.")  # fmt: skip
        for description, cents, day, category in (
            ("Electricity", 92_00, 8, "Housing"),
            ("Internet", 39_99, 10, "Subscriptions"),
            ("Home insurance", 28_50, 12, "Insurance"),
            ("Streaming", 17_99, 15, "Subscriptions"),
        ):
            rule(description, cents, day, category, source="JOINT", tags=FIXED)

        rule("Monthly travel pass", 88_80, 1, "Transport", source="CC-ALICE")
        rule("Phone", 15_99, 6, "Subscriptions", source="CC-BRUNO")
        rule("Gym", 34_90, 4, "Health", source="CC-ALICE", last=8)
        rule("Swimming pool", 22_00, 27, "Health", source="CC-ALICE", first=9)
        rule("Sofa", 89_00, 14, "Home", source="JOINT", first=3, installments=10, tags=FIXED)
        rule("Laptop", 74_90, 18, "Electronics", source="CC-BRUNO", first=18, installments=12)

        for description, cents, source, target in (
            ("Savings", 250_00, "CC-ALICE", "LIVRET-A"),
            ("Savings", 150_00, "CC-BRUNO", "LDDS"),
            ("Assurance-vie", 200_00, "CC-ALICE", "AV"),
            ("PEA", 150_00, "CC-BRUNO", "PEA"),
            ("Holiday fund", 90_00, "CC-ALICE", "HOLIDAYS"),
            ("Holiday fund", 70_00, "CC-BRUNO", "HOLIDAYS"),
        ):
            rule(description, cents, 3, "Savings", source=source, target=target)

        # This month: what is due by today. The rest is pending, as it would be.
        for pending in recurring.pending_for_period(self.this_month, self.storage):
            if pending.day_of_month <= self.today.day:
                recurring.post_rule(pending.id, self.this_month, self.storage)

    # --- Everyday life ---

    def add_spending(self) -> None:
        # comment, category, account, times a month, from and to how many cents
        habits = (
            ("Supermarket", "Groceries", "JOINT", 4, 62_00, 118_00),
            ("Market", "Groceries", "JOINT", 2, 14_00, 36_00),
            ("Restaurant", "Leisure", "JOINT", 2, 32_00, 78_00),
            ("Lunch", "Leisure", "CC-ALICE", 5, 9_50, 17_00),
            ("Clothes", "Shopping", "CC-ALICE", 2, 25_00, 140_00),
            ("Books", "Leisure", "CC-ALICE", 1, 9_00, 42_00),
            ("Weekend away", "Travel", "CC-ALICE", 1, 120_00, 420_00),
            ("Pottery class", "Leisure", "CC-ALICE", 2, 40_00, 90_00),
            ("Fuel", "Transport", "CC-BRUNO", 2, 48_00, 76_00),
            ("Lunch", "Leisure", "CC-BRUNO", 6, 9_00, 16_00),
            ("Concert or cinema", "Leisure", "CC-BRUNO", 2, 12_00, 65_00),
            ("Car upkeep", "Transport", "CC-BRUNO", 1, 90_00, 310_00),
            ("Photography", "Leisure", "CC-BRUNO", 1, 60_00, 260_00),
        )
        for month in self.months:
            for comment, category, source, times, low, high in habits:
                for _ in range(times):
                    day = f"{month}-{self.random.randint(1, 28):02d}"
                    self.post(day, self.random.randint(low, high), comment, category, source=source)

    def add_events_of_the_year(self) -> None:
        for month in self.months:
            match month[5:]:
                case "03":
                    self.post(f"{month}-11", 64_00, "Dentist", "Health", source="CC-ALICE")
                    self.post(f"{month}-19", 44_80, "Health refund", "Health", target="CC-ALICE")
                case "06":
                    self.post(f"{month}-26", 1_500_00, "Bonus", "Salary", target="CC-BRUNO")
                case "08":
                    self.post(f"{month}-03", 412_60, "Train tickets", "Travel", source="HOLIDAYS")
                    self.post(f"{month}-09", 890_00, "Holiday house", "Travel", source="HOLIDAYS")
                case "09":
                    self.post(f"{month}-16", 286_00, "Tax refund", "Taxes", target="CC-ALICE")
                case "12":
                    self.post(f"{month}-04", 335_00, "Flight tickets", "Travel", source="HOLIDAYS")
                    self.post(f"{month}-18", 184_00, "Presents", "Presents", source="CC-ALICE")
                    self.post(f"{month}-19", 142_00, "Presents", "Presents", source="CC-BRUNO")
                case _:
                    pass

    def add_tracked_entries(self) -> None:
        """Some resolved, by another entry or by a note, and some still waiting."""
        lent = self.post(f"{self.months[-8]}-07", 200_00, "Lent to Carla", "Friends",
                         source="CC-BRUNO", track=True)  # fmt: skip
        back = self.post(f"{self.months[-6]}-21", 200_00, "Carla paid back", "Friends",
                         target="CC-BRUNO")  # fmt: skip
        cash = self.post(f"{self.months[-5]}-13", 45_00, "Theatre tickets for Diego", "Friends",
                         source="CC-ALICE", track=True)  # fmt: skip
        deposit = self.post(f"{self.months[-3]}-09", 300_00, "Deposit for the summer house",
                            "Travel", source="JOINT", track=True)  # fmt: skip
        self.post(f"{self.months[-2]}-17", 120_00, "Glasses, to be refunded", "Health",
                  source="CC-ALICE", track=True)  # fmt: skip
        assert lent and back and cash and deposit  # all in past months
        ledger.resolve_txn(lent.id, self.storage, resolved_txn_id=back.id)
        ledger.resolve_txn(cash.id, self.storage, resolution_note="Diego paid in cash.")
        ledger.add_txn_note(deposit.id, "The owner returns it after the stay.", self.storage)
        ledger.add_txn_note(deposit.id, "Asked for news by email.", self.storage)

    def choose_groups(self) -> None:
        for category, group in (
            ("Investments", "savings"),
            ("Leisure", "leisure"),
            ("Subscriptions", "leisure"),
        ):
            category_groups.choose_group(
                CategoryGroupInput(category=category, group=group), self.storage
            )

    def save_what_is_left(self) -> None:
        """Every three months, keep enough for the next bills in each current account."""
        for month in self.past_months[2::3]:
            for source, target, kept in (
                ("CC-ALICE", "LIVRET-A", 3_300_00),
                ("CC-BRUNO", "LDDS", 2_900_00),
                ("JOINT", "HOLIDAYS", 1_900_00),
            ):
                left = balances.balance(self.ids[source], self.storage, as_of_period=month)
                spare = (left - kept) // 50_00 * 50_00
                if spare > 0:
                    comment = "What was left"
                    self.post(
                        f"{month}-28", spare, comment, "Savings", source=source, target=target
                    )

    def add_interest(self) -> None:
        """Paid in January, on what was saved at the end of the year."""
        for month in self.months[1:]:
            if month.endswith("-01"):
                year_end = shift_period(month, -1)
                for code in ("LIVRET-A", "LDDS"):
                    saved = balances.balance(self.ids[code], self.storage, as_of_period=year_end)
                    interest = round(saved * _YIELDS[code])
                    # The accounts have an expected return: the projection would count it twice.
                    self.post(
                        f"{month}-02", interest, "Interest", "Interest", target=code, tags=INTEREST
                    )

    # --- Investments ---

    def _prices(self, first: int, monthly_growth: float, swing: float) -> list[int]:
        """A price for each month, in cents."""
        prices = [first]
        for _ in self.months[1:]:
            prices.append(round(prices[-1] * (1 + self.random.gauss(monthly_growth, swing))))
        return prices

    def _paid_in(self, code: str, month: str) -> int:
        return balances.ledger_balance(self.ids[code], self.storage, as_of_period=month)

    def _record_value(self, code: str, month: str, cents: int) -> None:
        data = AccountValuationCreate(period=month, balance_cents=cents)
        valuations.record_valuation(self.ids[code], data, self.storage)

    def add_life_insurance_values(self) -> None:
        paid_in = value = _opening("AV")
        for month in self.past_months:
            now_paid_in = self._paid_in("AV", month)
            value = round(value * (1 + self.random.gauss(0.004, 0.012))) + now_paid_in - paid_in
            paid_in = now_paid_in
            self._record_value("AV", month, value)

    def add_stocks(self) -> None:
        """Trades made in the PEA, whose value each month is that of its shares plus its cash."""
        prices = {
            "WORLD": self._prices(98_00, 0.008, 0.025),
            "SOLAR": self._prices(45_00, 0.002, 0.06),
        }
        names = {"WORLD": "World index fund", "SOLAR": "Solar energy company"}
        ids: dict[str, int] = {}
        for ticker, name in names.items():
            instrument = InstrumentCreate(ticker=ticker, name=name)
            ids[ticker] = stocks.create_instrument(instrument, self.storage).id
        trades = {
            1: ("buy", "WORLD", 40),
            6: ("buy", "SOLAR", 20),
            10: ("buy", "WORLD", 8),
            15: ("sell", "SOLAR", 8),
            20: ("buy", "WORLD", 9),
        }
        spent = 0
        held = dict.fromkeys(ids, 0)
        for index, month in enumerate(self.past_months):
            if index in trades:
                kind, ticker, qty = trades[index]
                data = TradeCreate(
                    instrument_id=ids[ticker],
                    kind=kind,
                    date=f"{month}-12",
                    qty=qty,
                    price_cents=prices[ticker][index],
                    order_cost_cents=1_99,
                )
                trade = stocks.record_trade(data, self.storage)
                sign = 1 if kind == "buy" else -1
                spent += sign * stocks.net_cents(trade)
                held[ticker] += sign * qty
            shares = sum(qty * prices[ticker][index] for ticker, qty in held.items())
            self._record_value("PEA", month, self._paid_in("PEA", month) - spent + shares)
        for ticker, instrument_id in ids.items():
            stocks.update_price(instrument_id, prices[ticker][-1], self.storage)

    def add_shares_in_dollars(self) -> None:
        """Bruno's employer gives him shares every three months; he sold some of them twice."""
        employer = InstrumentCreate(ticker="ACME", name="Bruno's employer", currency="USD")
        instrument_id = stocks.create_instrument(employer, self.storage).id
        prices = self._prices(60_00, 0.01, 0.05)
        for index, month in enumerate(self.past_months):
            if index % 3 == 2:
                kind, qty, kept = "vesting", 15, 0.7
            elif index in (9, 18):
                kind, qty, kept = "sale", 20, 1.0
            else:
                continue
            gross = qty * prices[index]
            data = UsdEventCreate(
                instrument_id=instrument_id,
                date=f"{month}-15",
                kind=kind,
                qty=qty,
                gross_usd_cents=gross,
                net_usd_cents=round(gross * kept),
                fx_eur_per_usd=round(self.random.uniform(0.85, 0.95), 4),
            )
            event = usd.record_event(data, self.storage)
            if kind == "sale":
                euros = usd.euro_net_cents(event)
                self.post(f"{month}-17", euros, "Sale of shares", "Investments", target="CC-BRUNO")


def _opening(code: str) -> int:
    return next(opening for c, _, _, _, opening in _ACCOUNTS if c == code)


def fill_with_example(storage: Storage) -> None:
    example = _Example(storage)
    example.add_household()
    example.add_accounts()
    example.add_rules()
    example.add_spending()
    example.add_shares_in_dollars()
    example.add_tracked_entries()
    example.add_events_of_the_year()
    example.save_what_is_left()
    example.add_interest()
    example.add_life_insurance_values()
    example.add_stocks()
    example.choose_groups()
