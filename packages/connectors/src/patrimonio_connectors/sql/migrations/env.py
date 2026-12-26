from alembic import context
from sqlalchemy import Engine

from patrimonio_connectors.sql.tables import metadata

engine: Engine = context.config.attributes["engine"]
is_sqlite = engine.dialect.name == "sqlite"

with engine.connect() as connection:
    driver_connection = connection.connection.driver_connection
    assert driver_connection is not None
    if is_sqlite:
        # SQLite changes a table by rebuilding it, which must not cascade to the rows that
        # refer to it. This setting can only be changed outside a transaction.
        driver_connection.execute("PRAGMA foreign_keys = OFF")
    try:
        context.configure(
            connection=connection,
            target_metadata=metadata,
            render_as_batch=True,  # migrations that also work on SQLite
            transactional_ddl=True,
        )
        with context.begin_transaction():
            context.run_migrations()
            if is_sqlite:
                broken = connection.exec_driver_sql("PRAGMA foreign_key_check").all()
                if broken:
                    raise RuntimeError(f"the migration broke references: {broken}")
    finally:
        if is_sqlite:
            driver_connection.execute("PRAGMA foreign_keys = ON")
