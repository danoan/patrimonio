# Database migrations

The Postgres schema is defined in `packages/connectors/src/patrimonio_connectors/postgres/tables.py`
and versioned with Alembic, in the `migrations/` folder next to it. There is no `alembic.ini`:
migrations run from code (`postgres/schema.py`), through the CLI, on the database named by
`DATABASE_URL`.

```bash
patrimonio db upgrade              # create the schema, or apply pending migrations
patrimonio db revision "add x"     # write a migration from the changes made to tables.py
```

The API container runs `patrimonio db upgrade` every time it starts.

## Changing the schema

A stored field lives in two places that must agree: the core model
(`patrimonio_core/models.py`) and the column of the same name in `tables.py`.

1. Change both.
2. Have a development database at the current version (`patrimonio db upgrade`).
3. Run `patrimonio db revision "<what changes>"`. It writes a file under `migrations/versions/`.
4. **Review that file.** Autogenerate does not see renames (it drops and adds the column, losing
   the data), check constraints or data that needs converting.
5. Run `patrimonio db upgrade`, then the connector tests. They check that the migrations produce
   exactly what `tables.py` defines, and that every migration can be undone.

## Rules

1. Every schema change is a revision; never create tables by hand on a live database.
2. One revision per logical change, committed together with the code that needs it.
3. `downgrade()` must work.
4. Never edit a revision that has been deployed; write a new one.

## Data from the SQLite versions

Earlier versions kept everything in one SQLite file. `patrimonio db import-sqlite FILE` copies it
into an empty Postgres database; see [`deploy.md`](deploy.md#moving-from-the-sqlite-version).
