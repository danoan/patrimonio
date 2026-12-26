"""What undoing a change checks, compared with what the database enforces."""

import pytest
from sqlalchemy import UniqueConstraint

from patrimonio_connectors.sql.storage import SqlStorage
from patrimonio_connectors.sqlite import SqliteConnector
from patrimonio_core.recording import RECORDED

pytestmark = pytest.mark.integration


def test_keys_references_and_unique_values_are_those_of_the_tables(
    sqlite: SqliteConnector,
) -> None:
    with sqlite.transaction() as storage:
        assert isinstance(storage, SqlStorage)
        tables = {name: getattr(storage, name)._table for name in RECORDED}
    names = {table.name: name for name, table in tables.items()}
    for name, entity in RECORDED.items():
        table = tables[name]
        assert entity.key == tuple(table.primary_key.columns.keys()), name
        references = {key.parent.name: names[key.column.table.name] for key in table.foreign_keys}
        assert entity.references == references, name
        unique = {
            tuple(constraint.columns.keys())
            for constraint in table.constraints
            if isinstance(constraint, UniqueConstraint)
        }
        if name != "agents":  # never undone
            assert ({entity.unique} if entity.unique else set()) == unique, name
