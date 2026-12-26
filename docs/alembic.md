# Database migrations

The schema is defined in `packages/connectors/src/patrimonio_connectors/sql/tables.py`
and versioned with Alembic, in the `migrations/` folder next to it. There is no `alembic.ini`:
migrations run from code (`sql/schema.py`), through the CLI, on the database named by
`DATABASE_URL`.

```bash
patrimonio db upgrade              # create the schema, or apply pending migrations
patrimonio db revision "add x"     # write a migration from the changes made to tables.py
```

The API container runs `patrimonio db upgrade` every time it starts.

The same migrations serve Postgres and SQLite.

## Changing the schema

A stored field lives in two places that must agree: the core model
(`patrimonio_core/models.py`) and the column of the same name in `tables.py`.

1. Change both.
2. Have a development database at the current version (`patrimonio db upgrade`).
3. Run `patrimonio db revision "<what changes>"`. It writes a file under `migrations/versions/`.
4. **Review that file.** Autogenerate does not see renames (it drops and adds the column, losing
   the data), check constraints or data that needs converting.
5. Keep it valid on both databases. SQLite cannot alter most things in place, so changes to an
   existing table go inside `with op.batch_alter_table(...)`, as autogenerate writes them: on
   SQLite that rebuilds the table, on Postgres it is a plain `ALTER TABLE`. Raw SQL has to be
   understood by both. If the table has an `id`, add
   `table_kwargs={"sqlite_autoincrement": True}` to that call, or the rebuilt table will reuse the
   ids of deleted rows (a test checks this).
6. Run `patrimonio db upgrade`, then the connector tests. They check that the migrations produce
   exactly what `tables.py` defines, and that every migration can be undone.

## Rules

1. Every schema change is a revision; never create tables by hand on a live database.
2. One revision per logical change, committed together with the code that needs it.
3. `downgrade()` must work.
4. Never edit a revision that has been deployed; write a new one.

## Data from the first versions

The first versions kept everything in a SQLite file with other tables, which these migrations
do not upgrade. `patrimonio db import-sqlite FILE` copies it
into an empty database of either kind; see [`deploy.md`](deploy.md#moving-from-the-first-version).
