# Patrimônio

Private household wealth tracker couples. FastAPI + SQLModel + HTMX.

## Dev commands

```bash
# Bootstrap (first time)
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env && patrimonio db upgrade    # creates patrimonio.db (SQLite)

# Run (two terminals)
uvicorn patrimonio_web_api.main:create_app --factory --reload --port 8001
uvicorn patrimonio_web_client.main:create_app --factory --reload --port 8000
# and a third one, only for agents (Settings → Agents)
uvicorn patrimonio_mcp_server.main:create_app --factory --reload --timeout-graceful-shutdown 2 --port 8002

# Check (all must pass before committing)
ruff check . && ruff format --check . && pyright && pytest --cov

# Authoritative gate (same as CI)
tox
```

## Architecture

Six packages under `packages/`, each installable on its own:

```
web-client ──HTTP──► web-api ┐      (mcp-server ──HTTP──► web-api, too)
                             ├─► core ◄── connectors (SQLite, Postgres)
                         cli ┘
```

- **`core`** (`patrimonio_core`) — `models.py`, `schemas.py`, `services/`, `money.py`. Depends on pydantic only: no database, HTTP or terminal code.
  - `storage.py` is the persistence interface (`Storage`, with one repository per entity). Services take a `Storage` and never commit. Entities come back as detached copies: a change counts only once passed to `save`.
  - `memory.py` is an in-memory implementation, used by the tests of every package.
  - `recording.py` wraps a `Storage` to keep the history: interfaces open their transactions with `recording(connector, maker)`, and whatever is saved or deleted becomes one `Change`. A new entity goes in `RECORDED` (key, references and unique fields, which undoing relies on), and needs a name and its fields' labels under `history` in the locale files.
  - Services raise `DomainError` for broken rules and `NotFoundError` for missing entities.
- **`connectors`** (`patrimonio_connectors`) — implementations of `Storage`. `postgres.py` and `sqlite.py` only open the database; tables, queries and migrations are shared, in `sql/`, and must work on both. `sql/tables.py` holds the table definitions, whose columns match the fields of the core models. `DATABASE_URL` selects the connector (`config.py`), SQLite by default. A new repository method needs an implementation here and in `core/memory.py`, and a case in `test_storage_contract.py`, which runs on all three.
- **`web-api`** — JSON over core. Routers only translate HTTP; one transaction per request, committed before the response, and recorded in the history unless it is a GET. The header `X-Agent` has the client id of the agent it is for. Errors are always `{"detail": "<message>"}` with 404 or 422. No authentication: never expose it publicly.
- **`web-client`** — `api.py` is the only way to data; never import connectors or call services that need a `Storage` here. `forms.py` turns typed text into values, `routers/` render, `templates/` hold no Python logic (use Jinja2 filters for formatting).
- **`mcp-server`** — what agents connect to (MCP over HTTP). `authentication.py` asks the web API who each request comes from, by its token, so a revoked one stops at once. `tools.py` has the tools that read, `recording.py` those that record and `editing.py` those that change what exists: a valid token opens all of them, so choosing what to expose is the only limit. None gives gross salaries or tax rates, or deletes. Amounts are text in units (`answers.py`), accounts and categories go by name (`lookup.py`). Never import connectors here.
- **`cli`** — Typer commands calling core on the configured database.

## Design decisions

**Money is never a float.** Storage and models hold integer cents; calculations use `Decimal`. The helpers are in `patrimonio_core/money.py`. Typed amounts become cents only through `parse_cents` (and percentages through `parse_percent`) — never `int(float(x) * 100)`, which drops cents. Format at the edge with `| eur` / `| usd` / `| pct` Jinja2 filters.

**The ledger is the source of truth — except for accounts with recorded valuations.**
```
balance(account) = opening_cents + Σ inflows − Σ outflows     (dated up to today)
```
Balances, tier totals, and grand total are always computed — never stored (except the `networth_snapshot` cache of past months). **Exception:** if an account has any `AccountValuation` row (a manually recorded monthly mark-to-market balance — for wrappers like assurance-vie whose value moves with the market, not with ledger flows), `balance()` returns the latest one up to the current month instead. What is dated later does not count yet; `with_later_entries()` also gives the balance with it, and the projection adds it in its own month. `patrimonio_core/services/valuations.py` also derives, per account: `net_contributed_cents` (the ledger-only formula above, i.e. cost basis) and `unrealized_gain_cents` (latest valuation − cost basis), plus a per-period `valuation_history` that nets out that period's ledger contributions from the raw balance delta to isolate market-driven gain/loss.

**Recurring rules:**
- `update_rule` affects *future* posts only — already-posted events are immutable.
- `skip_rule` affects one month only and does not carry forward.
- Installment rules auto-stop when `posted_count == installments`.
- `finish_rule` ends a rule with the current month, skipping it if it was not posted. A rule is finished once no month up to its last one is left to post or skip.

**Stock positions** use weighted average cost (not FIFO). Realized gain and PFU reserve are computed and stored on the sell row for auditability.

**USD equity events** (vesting/sale): gross and net amounts are stored, the price per share is derived (`gross ÷ qty`; `qty` is empty on older events). `withholding = gross − net`; `euro_net = net_usd × fx`. FX rate stored per event.

**Agents** (`patrimonio_core/services/agents.py`): each has a client id, which is not secret, and a token, shown only when it is created. Only the SHA-256 of the token is stored. Revoking deletes the agent.

**History** (`patrimonio_core/services/history.py`): changes are kept forever and undone one at a time, by putting their rows back. Undoing is refused if a row was changed since, or if the result would break a reference, a unique value or the gain of a later sale. It is a change too, so it can be undone.

**Couple split:** `Person` tracks `gross_cents` (informational), `net_before_taxes_cents` (actual monthly take-home before PAS is withheld) and `net_taxable_cents` (*net imposable* on the payslip — after social contributions, before income tax). The `prélèvement à la source` (PAS) withholding applies to `net_taxable_cents`, not gross or take-home: `withheld = net_taxable_cents × withholding_rate`. Net income = `net_before_taxes_cents − withheld`. Each person's proportion = `net_income_i / Σ net_income`. Each person contributes the same percentage of their net income toward this period's fixed costs; what's left over is their inferred personal spending money (`patrimonio_core/services/division.py`). "Fixed costs" = the period's posted `Txn` rows carrying the fixed-expense tag configured on the Settings page (a `Setting` row, key `fixed_expense_tag`, any tag, existing or new — `post_rule` copies a rule's `tags` onto the `Txn` it posts). If no tag is configured, fixed costs are 0. The period is a date range chosen on the page, the current month by default. The income is that of the payslips of its months: for one without a payslip, the closest one is used (or the amounts of `Person`, if there is none) and the income is marked as an estimate. So the personal money of past months is computed, never stored.

**Groups of categories** (`patrimonio_core/services/category_groups.py`): every category is in `savings`, `expenses` or `leisure`, which the overview compares in a pie chart, with the personal money of the split in `leisure`. Categories are only a text in entries and rules, so what is stored is the group chosen for one, by its name; the others are in `expenses`.

**Payslips** (`patrimonio_core/services/payslips.py`): one per person and month, read from a PDF that is not kept. The latest one sets the person's amounts and PAS rate, and `net_taxable_avg_cents` is the average of those of the 12 months ending with it, stored in the same transaction. `payslip_reader.py` finds the values by their labels, and leaves out what is not certain: the web client shows what was read to be checked before it is saved, and agents get a refusal. `payslip_pdf.py` in `web-api` runs `pdftotext`, or OCR with `tesseract`. Payslips are private: never put a real one in the repository, or send one to another service.

**Annual income tax estimate** (`patrimonio_core/services/income_tax.py`): `annual_gross = gross_cents × 12`. Taxable income is estimated as `net_taxable_avg_cents × 12` (the person's 12-month average net taxable income, a separate field, manually maintained if there are no payslips, from the current-month `net_taxable_cents` used for the PAS split above). `deduction = annual_gross − taxable` is a derived display figure only (an estimate of professional expenses already netted out on the payslip), not an input to the bracket calc. `compute_tax_for_income` (the standalone marginal-bracket calculator, used independently of `Person`) still applies the flat 10 % professional deduction to whatever gross figure it's given.

## Testing

Tests live in `packages/<name>/tests/`, with two pytest markers:

- `@pytest.mark.unit` — pure domain tests on `InMemoryStorage`. One module per service in `packages/core/tests/`.
- `@pytest.mark.integration` — HTTP, the terminal, or a real database. The web client's tests run against the real API, over an in-memory storage.

The connector tests always run on SQLite (temporary files). Those on Postgres need `TEST_DATABASE_URL` (a server they may create temporary schemas on) and are skipped without it — set it whenever `core/storage.py` or `connectors` change.

Coverage floor is 85%. Services should approach 100%; routers are lighter.

## Documentation

Project docs live in `docs/`. Current guides:

- [`docs/alembic.md`](docs/alembic.md) — changing the database schema
- [`docs/deploy.md`](docs/deploy.md) — Docker deployment, and importing the data of the first version

When working on a feature, if a workflow, tool, or non-obvious process seems worth documenting, ask the user whether to add a guide before writing it.

Note: the one-off spreadsheet-migration pipeline (`scripts/` — CSV readers and `ingest.py`) has been removed from the working tree; it did its job seeding the ledger from the original Google Sheet and isn't part of the running app.

## Specs and changes (OpenSpec)

- `openspec/specs/<area>/spec.md` — what the application does today: requirements with scenarios. Known gaps are listed in the Purpose.
- `openspec/changes/<name>/` — one folder per change being considered or made: `proposal.md` (why and what), `specs/` (requirements added, modified or removed), `design.md` (decisions, if any), `tasks.md`. Finished ones move to `changes/archive/YYYY-MM-DD-<name>/`.

Before changing behavior, look for the spec and for an open change. A change to what users or API clients can observe starts as a folder there, agreed with the user before the code is written; when it is done, its requirements are merged into `specs/`. Refactors, typos and fixes that restore what a spec already says need none.

Validate after editing (needs Docker only; with Node 22 or later, run the last line's `npx` command directly):

```bash
docker run --rm -e OPENSPEC_TELEMETRY=0 -v "$PWD/openspec:/repo/openspec:ro" -w /repo node:22-alpine \
  npx -y @fission-ai/openspec@2.4.2 validate --all --strict
```

## Conventions

- **Language:** everything in the repo is English — file names, routes, identifiers, DB tables/columns, stored values, translation keys, comments, test fixtures, commit messages. Portuguese exists only as text in the locale file. Names of French tax schemes (PFU, PAS) are kept as proper nouns.
- **Localization:** UI supports Brazilian Portuguese (`pt-BR`, default) and English via a cookie-based switch in the sidebar. Every user-facing string is a dotted key resolved through the `t()` Jinja global (`templates_env.py` in the web client), backed by one `i18n/<locale>.json` per language — templates and JS never contain literal text. Locales are discovered from the files, so adding a language needs no code change.
- **Tier values:** exactly `"immediate"`, `"deferred"`, `"allocated"` — no aliases. Display labels come from the `tier.*` translation keys.
- **Period format:** `"YYYY-MM"` (e.g. `"2024-01"`). `day_of_month` capped at 28.
- **Currency:** `"EUR"` (default) or `"USD"`. No cross-currency arithmetic without explicit FX.
- Full type hints everywhere. `pyright` strict mode — a PR that doesn't type-check doesn't merge.
- No `print` — use stdlib `logging`.
