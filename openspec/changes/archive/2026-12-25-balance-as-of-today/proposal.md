# Balance as of today

## Why

The current balance of an account includes entries dated in the future. Posting next month's rules today
changes the balances and the net worth at once, by money that has not moved yet.

## What Changes

- The current balance of an account counts what is dated up to today. An entry with a later date counts
  from that day on, with nothing to do.
- The net worth, its tiers, the last month of its history and the gain of valued accounts follow the same
  rule.
- The page of an account also shows the balance with the later entries, if there are any.
- The projection adds the entries already recorded for a later date in their own month, and does not
  apply a rule again in a month where it was posted or skipped.

**Figures that will change:** balances and net worth, wherever there are entries or valuations dated in
the future; the current month in the chart of the overview; and the projection, which today counts
twice the rules posted ahead.

Out of scope: the other known gaps of the projection, and the stale history of past months
(`fix-stale-networth-history`).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `accounts`: the current balance, and the gain of valued accounts.
- `net-worth`: the current month of the history, and the projection.
- `web-client`: the balance with later entries.

## Impact

- `core`: `services/balances.py`, `valuations.py`, `networth.py` and `projection.py`.
- `web-api`: the balance of an account also says what it will be with the later entries.
- `web-client`: the page of an account. The CLI shows the new balances without changes to it.
- No change to the database.
