"""What every command needs: a storage, readable errors, input parsing and tables."""

from collections.abc import Generator, Sequence
from contextlib import contextmanager
from datetime import date
from typing import Annotated, NoReturn

import typer
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError, ProgrammingError

from patrimonio_connectors.config import connector_from_env
from patrimonio_connectors.errors import UnusableDatabaseError
from patrimonio_core.errors import DomainError
from patrimonio_core.models import Account, Maker
from patrimonio_core.money import parse_cents
from patrimonio_core.recording import recording
from patrimonio_core.services import accounts
from patrimonio_core.storage import Connector, Storage


def fail(message: str) -> NoReturn:
    typer.echo(f"Error: {message}", err=True)
    raise typer.Exit(1)


@contextmanager
def readable_errors() -> Generator[None]:
    """End the command with one line instead of a traceback, for the errors users cause."""
    try:
        yield
    except ValidationError as exc:
        parts = (
            f"{'.'.join(str(p) for p in e['loc'])}: {e['msg'].removeprefix('Value error, ')}"
            for e in exc.errors()
        )
        fail("; ".join(parts))
    except DomainError as exc:
        fail(str(exc))
    except UnusableDatabaseError as exc:
        fail(str(exc))
    except (OperationalError, ProgrammingError) as exc:
        message = f"cannot use the database: {exc.orig}"
        # Postgres reports a missing table as the latter, SQLite as the former.
        if isinstance(exc, ProgrammingError) or "no such" in str(exc.orig):
            message += "\nIs the schema up to date? Run: patrimonio db upgrade"
        fail(message)


@contextmanager
def open_storage(ctx: typer.Context) -> Generator[Storage]:
    """One transaction on the configured database; undone if the command fails."""
    with readable_errors():
        connector: Connector = ctx.obj or connector_from_env()
        with recording(connector, Maker(made_by="cli")) as storage:
            yield storage


def cents(raw: str) -> int:
    try:
        return parse_cents(raw)
    except ValueError as exc:
        raise DomainError(f"{raw!r} is not an amount") from exc


DateOption = Annotated[str, typer.Option("--date", help="YYYY-MM-DD. Default: today.")]


def today() -> str:
    return date.today().isoformat()


def account_by_code(code: str, storage: Storage) -> Account:
    account = accounts.get_account(code, storage)
    if account is None:
        raise DomainError(f"account '{code}' not found")
    return account


def account_id_by_code(code: str | None, storage: Storage) -> int | None:
    return account_by_code(code, storage).id if code else None


def print_table(headers: Sequence[str], rows: Sequence[Sequence[str]], numeric: set[int]) -> None:
    """Left-aligned columns, except the `numeric` ones."""
    widths = [max(len(row[i]) for row in [headers, *rows]) for i in range(len(headers))]
    for row in [headers, *rows]:
        cells = (
            cell.rjust(width) if i in numeric else cell.ljust(width)
            for i, (cell, width) in enumerate(zip(row, widths, strict=True))
        )
        typer.echo("  ".join(cells).rstrip())
