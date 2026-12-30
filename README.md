# Patrimônio

A private household wealth tracker for two people, built to replace a shared Google Sheet with a proper auditable ledger. A Python library at the core, with a web API, a server-rendered web UI (no SPA, no JS build step) and a command line on top.

## What it does

- **Accounts & ledger** — every account balance is derived from `opening + Σ inflows − Σ outflows`, never stored. Accounts marked with recorded valuations (e.g. an assurance-vie wrapper) use the latest manual valuation instead, with cost basis and unrealized gain computed against the ledger.
- **Recurring rules** — recurring income/expenses post automatically each period; edits apply to future posts only, skips are one-month-only, and installment plans auto-stop.
- **Dashboard / Overview** — net worth by tier (`immediate`, `deferred`, `allocated`) and a net-worth history chart.
- **Couple split** — splits this period's fixed costs between two people proportionally to net income, using the PAS (prélèvement à la source) withholding model.
- **EUR stocks** — weighted-average-cost position tracking with realized gain and PFU reserve computed per sell.
- **USD equity events** — vesting and sale events with withholding, FX conversion to EUR, and net proceeds tracking.
- **Projection** — expected net worth in the next months, with a cautious and an optimistic total, from the recurring rules, the average of irregular money and the return expected of each account. A help button explains how it is computed.
- **Income tax estimate** — annual income tax estimate from gross income and marginal brackets.
- **Agents** — Claude Code, or any program that speaks MCP, can connect with a token created in the settings, answer questions about the household's money, record entries, stock events and payslips, create and post recurring rules, and correct entries and rules. They cannot delete, and what they do can be undone.
- **Settings** — accounts, persons, PFU rate, and other configuration.
- **Payslips** — upload a French payslip in PDF in the settings, and the salary, PAS rate and 12-month average of that person are updated. It is read on the server itself, with `pdftotext` and, if it is scanned, `tesseract`: no other service sees it, and it is not kept. The Docker image includes them; elsewhere, install `poppler-utils`, `tesseract-ocr` and `tesseract-ocr-fra`. To see what is read from a file, without saving it: `python -m patrimonio_web_api.payslip_pdf FILE`.

## Structure

```
packages/
  core/         the library: models, schemas, logic, and the storage interface
  connectors/   storage implementations: SQLite and Postgres
  web-api/      JSON API over core
  web-client/   the web UI (server-rendered Jinja2 + HTMX), a client of web-api
  mcp-server/   what agents such as Claude connect to, a client of web-api
  cli/          terminal interface over core
```

```
browser → web-client ┐
agents → mcp-server ─┴→ web-api ┐
                                ├→ core ←─ implements storage ─ connectors → SQLite or Postgres
                terminal → cli ─┘
```

- **core** depends on no database and no web framework, only on pydantic. Each operation is a
  function that takes a `Storage` (`patrimonio_core/storage.py`). It includes an in-memory one,
  so the library works by itself:

  ```python
  from patrimonio_core.memory import InMemoryStorage
  from patrimonio_core.schemas import AccountCreate
  from patrimonio_core.services import accounts, balances

  storage = InMemoryStorage()
  accounts.create_account(
      AccountCreate(
          code="SAV",
          name="Savings",
          tier="immediate",
          account_type="savings",
          opening_cents=100_00,
          opening_date="2026-01-01",
      ),
      storage,
  )
  balances.grand_total(storage)  # 10000
  ```

- **web-api** and **cli** open one database transaction per request or command, committed only
  if it succeeds.
- **web-client** and **mcp-server** never touch the database: everything goes through the API.

Python 3.12, FastAPI, SQLAlchemy Core, Alembic, Typer; `pyright` strict, `ruff`, `pytest`.

## Getting started

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
patrimonio db upgrade      # creates patrimonio.db

# in separate terminals
uvicorn patrimonio_web_api.main:create_app --factory --reload --port 8001
uvicorn patrimonio_web_client.main:create_app --factory --reload --port 8000
uvicorn patrimonio_mcp_server.main:create_app --factory --reload --timeout-graceful-shutdown 2 --port 8002  # only for agents
```

To try the application without entering anything, create a separate database with two years of an
invented couple, and start the API on it. Your own data is not touched:

```bash
patrimonio db example      # creates example.db
DATABASE_URL=sqlite:///example.db uvicorn patrimonio_web_api.main:create_app --factory --port 8001
```

The data is kept in a SQLite file, `patrimonio.db`. Requests take turns using it, which is fine for
a household. To use a Postgres server instead, set `DATABASE_URL` in `.env` to
`postgresql://user:password@host/database`.

The UI is at `http://127.0.0.1:8000`, the API's interactive documentation at
`http://127.0.0.1:8001/docs`. The UI defaults to Brazilian Portuguese, with a language switch in
the sidebar (cookie-based).

From the terminal:

```bash
patrimonio accounts add CC "Checking" --tier immediate
patrimonio transactions add 19,99 --from CC --comment Lunch
patrimonio networth
patrimonio --help
```

## Localization

Code, routes, stored values and translation keys are English; everything the web UI says lives in
`packages/web-client/src/patrimonio_web_client/i18n/<locale>.json`. To change a text, edit that
file. To add a language, copy `en.json` to a new file named after its locale code (e.g.
`fr.json`), translate the values, and restart — it shows up in the sidebar under its own
`locale.name` / `locale.short_name`. The tests check that all catalogs have the same keys and
placeholders. The CLI and the API's error messages are in English only.

## Checks

```bash
ruff check . && ruff format --check . && pyright && pytest --cov   # before committing
tox                                                                # the same, in clean environments
```

Each package has its tests next to it (`pytest packages/core` runs one package). The tests of the
connectors run on SQLite, and also on Postgres if `TEST_DATABASE_URL` names a server they may use.
They work in temporary schemas there and leave nothing behind:

```bash
docker run -d --rm --name patrimonio-test-db -p 127.0.0.1:5432:5432 -e POSTGRES_PASSWORD=test postgres:17-alpine
TEST_DATABASE_URL=postgresql://postgres:test@127.0.0.1:5432/postgres pytest
```

## Documentation

- [`openspec/specs/`](openspec/specs) — what the application does, area by area;
  [`openspec/changes/`](openspec/changes) — changes being considered or made
- [`docs/deploy.md`](docs/deploy.md) — running it with Docker behind Traefik, and moving the data
  of the first version
- [`docs/alembic.md`](docs/alembic.md) — changing the database schema

## Conventions

- Money is never a float — integer cents in storage, `Decimal` for calculations.
- Tier values are exactly `"immediate"`, `"deferred"`, `"allocated"`.
- Periods use `"YYYY-MM"` format; `day_of_month` is capped at 28.
- Currencies are `"EUR"` (default) or `"USD"`, with no implicit cross-currency arithmetic.
- All text in the web UI goes through the `t()` i18n helper — templates never contain literal text.
