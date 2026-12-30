from typing import Annotated

import typer

from patrimonio_cli import database
from patrimonio_cli.support import (
    DateOption,
    account_by_code,
    account_id_by_code,
    cents,
    open_storage,
    print_table,
    today,
)
from patrimonio_core.models import Txn
from patrimonio_core.money import fmt_eur, fmt_pct, fmt_usd
from patrimonio_core.periods import current_period
from patrimonio_core.schemas import AccountCreate, PeriodInput, TxnCreate
from patrimonio_core.services import accounts, balances, division, ledger, projection, recurring
from patrimonio_core.storage import Storage

app = typer.Typer(help="Patrimônio: household wealth tracker.", no_args_is_help=True)
accounts_app = typer.Typer(help="Accounts and their balances.", no_args_is_help=True)
txns_app = typer.Typer(help="Transactions.", no_args_is_help=True)
rules_app = typer.Typer(help="Recurring rules.", no_args_is_help=True)
app.add_typer(accounts_app, name="accounts")
app.add_typer(txns_app, name="transactions")
app.add_typer(rules_app, name="recurring")
app.add_typer(database.app, name="db")

PeriodOption = Annotated[str, typer.Option("--period", help="YYYY-MM. Default: this month.")]


def _money(amount: int, currency: str) -> str:
    return fmt_usd(amount) if currency == "USD" else fmt_eur(amount)


# --- Accounts ---


@accounts_app.command("list")
def list_accounts(
    ctx: typer.Context,
    all_: Annotated[bool, typer.Option("--all", help="Include deactivated accounts.")] = False,
) -> None:
    with open_storage(ctx) as storage:
        rows = [
            (
                a.code,
                a.name,
                a.tier,
                a.account_type,
                _money(balances.balance(a.id, storage), a.currency),
            )
            for a in accounts.list_accounts(storage, active_only=not all_)
        ]
    print_table(("CODE", "NAME", "TIER", "TYPE", "BALANCE"), rows, numeric={4})


@accounts_app.command("add")
def add_account(
    ctx: typer.Context,
    code: str,
    name: str,
    tier: Annotated[str, typer.Option(help="immediate, deferred or allocated.")],
    opening: Annotated[str, typer.Option(help="Opening balance.")] = "0",
    opening_date: DateOption = "",
    type_: Annotated[
        str, typer.Option("--type", help="checking, savings or variable.")
    ] = "checking",
    currency: str = "EUR",
) -> None:
    with open_storage(ctx) as storage:
        account = accounts.create_account(
            AccountCreate(
                code=code,
                name=name,
                tier=tier,
                account_type=type_,
                currency=currency,
                opening_cents=cents(opening),
                opening_date=opening_date or today(),
            ),
            storage,
        )
    typer.echo(f"Added account {account.code}.")


@accounts_app.command("statement")
def show_statement(ctx: typer.Context, code: str) -> None:
    """Every transaction of one account, with its running balance."""
    with open_storage(ctx) as storage:
        account = account_by_code(code, storage)
        rows = [
            (
                str(row.txn.id),
                row.txn.date,
                row.txn.comment or "",
                _money(
                    row.txn.amount_cents if row.direction == "in" else -row.txn.amount_cents,
                    account.currency,
                ),
                _money(row.running_balance, account.currency),
            )
            for row in ledger.account_statement(account.id, storage)
        ]
    print_table(("ID", "DATE", "COMMENT", "AMOUNT", "BALANCE"), rows, numeric={0, 3, 4})


# --- Transactions ---


def _print_txns(txns: list[Txn], storage: Storage) -> None:
    codes = {a.id: a.code for a in accounts.list_accounts(storage, active_only=False)}
    rows = [
        (
            str(t.id),
            t.date,
            codes.get(t.from_account or 0, "—"),
            codes.get(t.to_account or 0, "—"),
            fmt_eur(t.amount_cents),
            t.category or "",
            t.comment or "",
        )
        for t in txns
    ]
    print_table(("ID", "DATE", "FROM", "TO", "AMOUNT", "CATEGORY", "COMMENT"), rows, numeric={0, 4})


@txns_app.command("list")
def list_transactions(ctx: typer.Context, limit: Annotated[int, typer.Option(min=1)] = 20) -> None:
    """The most recent transactions."""
    with open_storage(ctx) as storage:
        _print_txns(ledger.recent_txns(storage, limit), storage)


@txns_app.command("search")
def search_transactions(
    ctx: typer.Context, text: str, limit: Annotated[int, typer.Option(min=1)] = 20
) -> None:
    """Transactions whose comment, category or date contains TEXT."""
    with open_storage(ctx) as storage:
        _print_txns(ledger.search_txns(text, 0, storage, limit), storage)


@txns_app.command("add")
def add_transaction(
    ctx: typer.Context,
    amount: Annotated[str, typer.Argument(help="For example 19.99 or 19,99.")],
    from_: Annotated[str | None, typer.Option("--from", help="Code of the paying account.")] = None,
    to: Annotated[str | None, typer.Option("--to", help="Code of the receiving account.")] = None,
    date: DateOption = "",
    category: str | None = None,
    comment: str | None = None,
    tags: Annotated[str | None, typer.Option(help="Comma-separated.")] = None,
) -> None:
    """Record money leaving an account (--from), entering one (--to), or moving between two."""
    with open_storage(ctx) as storage:
        txn = ledger.create_txn(
            TxnCreate(
                date=date or today(),
                from_account=account_id_by_code(from_, storage),
                to_account=account_id_by_code(to, storage),
                amount_cents=cents(amount),
                category=category,
                comment=comment,
                tags=tags,
            ),
            storage,
        )
    typer.echo(f"Added transaction {txn.id}: {fmt_eur(txn.amount_cents)} on {txn.date}.")


@txns_app.command("delete")
def delete_transaction(
    ctx: typer.Context,
    txn_id: int,
    yes: Annotated[bool, typer.Option("--yes", help="Do not ask for confirmation.")] = False,
) -> None:
    with open_storage(ctx) as storage:
        _print_txns([ledger.require_txn(txn_id, storage)], storage)
    if not yes:  # asked outside a transaction, which could keep others waiting
        typer.confirm("Delete this transaction?", abort=True)
    with open_storage(ctx) as storage:
        ledger.delete_txn(txn_id, storage)
    typer.echo(f"Deleted transaction {txn_id}.")


# --- Recurring rules ---


@rules_app.command("list")
def list_rules(ctx: typer.Context, period: PeriodOption = "") -> None:
    """Ongoing rules, and whether each is still pending for the period."""
    with open_storage(ctx) as storage:
        overview = recurring.overview(
            PeriodInput(period=period or current_period()).period, storage
        )
    rows = [
        (
            str(rule.id),
            rule.description,
            str(rule.day_of_month),
            fmt_eur(rule.amount_cents),
            "pending" if rule.id in overview.pending_ids else "",
        )
        for rule in overview.active_rules
    ]
    print_table(("ID", "DESCRIPTION", "DAY", "AMOUNT", overview.period), rows, numeric={0, 2, 3})


@rules_app.command("post")
def post_rules(
    ctx: typer.Context,
    rule_ids: Annotated[
        list[int] | None, typer.Argument(help="Default: every pending rule.")
    ] = None,
    period: PeriodOption = "",
) -> None:
    """Create the period's transactions from its rules."""
    with open_storage(ctx) as storage:
        month = PeriodInput(period=period or current_period()).period
        if rule_ids:
            events = [recurring.post_rule(rule_id, month, storage) for rule_id in rule_ids]
        else:
            events = recurring.post_all_pending(month, storage)
    typer.echo(f"Posted {len(events)} rule(s) for {month}.")


@rules_app.command("skip")
def skip_rule(ctx: typer.Context, rule_id: int, period: PeriodOption = "") -> None:
    """Leave a rule out of one month."""
    with open_storage(ctx) as storage:
        month = PeriodInput(period=period or current_period()).period
        recurring.skip_rule(rule_id, month, storage)
    typer.echo(f"Skipped rule {rule_id} for {month}.")


# --- Reports ---


@app.command("networth")
def show_networth(ctx: typer.Context) -> None:
    """Net worth by tier."""
    with open_storage(ctx) as storage:
        networth = balances.networth(storage)
    rows = [(tier, fmt_eur(total)) for tier, total in networth.tier_totals.items()]
    rows.append(("total", fmt_eur(networth.grand_total)))
    print_table(("TIER", "AMOUNT"), rows, numeric={1})


@app.command("projection")
def show_projection(
    ctx: typer.Context, months: Annotated[int, typer.Option(min=1, max=1200)] = 12
) -> None:
    """Expected net worth over the coming months."""
    with open_storage(ctx) as storage:
        projected = projection.project(storage, months).months
    rows = [
        (m.period, *map(fmt_eur, (m.cautious_total, m.grand_total, m.optimistic_total)))
        for m in projected
    ]
    print_table(("MONTH", "CAUTIOUS", "EXPECTED", "OPTIMISTIC"), rows, numeric={1, 2, 3})


@app.command("split")
def show_split(ctx: typer.Context) -> None:
    """How this month's fixed costs are shared between the people of the household."""
    with open_storage(ctx) as storage:
        split = division.compute_split(storage)
    rows = [
        (
            p.person.name,
            fmt_eur(p.net_income_cents),
            fmt_pct(float(p.proportion)),
            fmt_eur(p.contribution_cents),
            fmt_eur(p.personal_cents),
        )
        for p in split.people
    ]
    print_table(("PERSON", "NET INCOME", "SHARE", "PAYS", "KEEPS"), rows, numeric={1, 2, 3, 4})
    typer.echo(f"Fixed costs: {fmt_eur(split.total_fixed_cents)}")
