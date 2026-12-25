# Example database

## Why

Trying the application, or showing it to someone, needs data in every page. Entering it takes hours, and one's own is private.

## What Changes

- `patrimonio db example` creates a SQLite file with two years of an invented couple, until today: accounts, transactions, recurring rules, valuations, stocks, shares in dollars, salaries and taxes.
- It only creates new files, and does not use the configured database.

Out of scope: filling a Postgres server, and accounts in dollars, whose balance would be added to the net worth as if in euros (a known gap of `net-worth`).

**Figures that will change:** none.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `cli`: the new command.

## Impact

- `cli`: the command and the data. No other package changes.
