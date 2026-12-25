from pathlib import Path
from typing import Annotated

import typer

from patrimonio_cli.example import fill_with_example
from patrimonio_cli.support import readable_errors
from patrimonio_connectors.config import connect, connector_from_env
from patrimonio_connectors.sql import schema
from patrimonio_connectors.sqlite_import import import_sqlite
from patrimonio_core.errors import DomainError

app = typer.Typer(
    help="Maintain the database DATABASE_URL names (default: patrimonio.db, here).",
    no_args_is_help=True,
)


@app.command("upgrade")
def upgrade() -> None:
    """Create the schema, or bring it up to date."""
    with readable_errors():
        schema.upgrade(connector_from_env())
    typer.echo("The database schema is up to date.")


@app.command("revision")
def create_revision(message: str) -> None:
    """For developers: write a migration for the changes made to the table definitions."""
    with readable_errors():
        schema.create_revision(connector_from_env(), message)


@app.command("import-sqlite")
def import_from_sqlite(
    file: Annotated[Path, typer.Argument(help="Database file of an earlier version.")],
) -> None:
    """Copy the data of the first versions. The file is only read; the target must be empty."""
    with readable_errors():
        connector = connector_from_env()
        schema.upgrade(connector)
        report = import_sqlite(file, connector)
    for table, rows in report.copied.items():
        typer.echo(f"{table}: {rows}")
    for warning in report.warnings:
        typer.echo(f"Warning: {warning}", err=True)
    typer.echo(f"Imported {sum(report.copied.values())} rows.")


@app.command("example")
def create_example(
    file: Annotated[Path, typer.Argument(help="Database file to create.")] = Path("example.db"),
) -> None:
    """Create a separate database with two years of an invented couple, to try the application.

    The database DATABASE_URL names is neither read nor changed.
    """
    with readable_errors():
        if file.exists():
            raise DomainError(f"{file} already exists: delete it first, or give another name")
        connector = connect(f"sqlite:///{file}")
        try:
            schema.upgrade(connector)
            with connector.transaction() as storage:
                fill_with_example(storage)
        except BaseException:
            connector.close()
            file.unlink(missing_ok=True)  # created above, and of no use half filled
            raise
        connector.close()
    typer.echo(f"Created {file}. To use it, start the API with DATABASE_URL=sqlite:///{file}")
