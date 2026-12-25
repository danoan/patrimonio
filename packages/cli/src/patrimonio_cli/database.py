from pathlib import Path
from typing import Annotated

import typer

from patrimonio_cli.support import readable_errors
from patrimonio_connectors.config import connector_from_env
from patrimonio_connectors.sql import schema
from patrimonio_connectors.sqlite_import import import_sqlite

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
