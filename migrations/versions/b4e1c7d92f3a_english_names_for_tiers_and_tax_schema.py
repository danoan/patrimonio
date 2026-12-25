"""english names for tier values and tax tables/columns

Renames only — no amounts, rates or rows change.

Revision ID: b4e1c7d92f3a
Revises: a7ed7cc4ebaa
Create Date: 2026-12-24 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b4e1c7d92f3a"
down_revision: str | None = "a7ed7cc4ebaa"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TIERS = {"Imediato": "immediate", "Diferido": "deferred", "Alocado": "allocated"}
_PERSON_COLUMNS = {
    "net_imposable_cents": "net_taxable_cents",
    "net_imposable_avg_cents": "net_taxable_avg_cents",
    "ir_rate": "withholding_rate",
}


def _rename_table(old: str, new: str) -> None:
    # Starting the app before migrating makes `create_all` add an empty `new` table.
    conn = op.get_bind()
    if new in sa.inspect(conn).get_table_names():
        if conn.execute(sa.text(f"SELECT COUNT(*) FROM {new}")).scalar_one():
            raise RuntimeError(f"both {old} and {new} hold rows; resolve by hand before migrating")
        op.drop_table(new)
    op.rename_table(old, new)


def _rename_person_columns(names: dict[str, str]) -> None:
    with op.batch_alter_table("person") as batch_op:
        for old, new in names.items():
            batch_op.alter_column(old, new_column_name=new)


def _rename_tiers(names: dict[str, str]) -> None:
    for table in ("account", "networthsnapshot"):
        for old, new in names.items():
            op.execute(
                sa.text(f"UPDATE {table} SET tier = :new WHERE tier = :old").bindparams(
                    new=new, old=old
                )
            )


def upgrade() -> None:
    _rename_table("irbracket", "taxbracket")
    _rename_person_columns(_PERSON_COLUMNS)
    _rename_tiers(_TIERS)


def downgrade() -> None:
    _rename_tiers({new: old for old, new in _TIERS.items()})
    _rename_person_columns({new: old for old, new in _PERSON_COLUMNS.items()})
    _rename_table("taxbracket", "irbracket")
