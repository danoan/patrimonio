# Fix the stale net worth history

## Why

The totals of a past month are saved the first time the history is shown, and never computed again.
Adding, correcting or deleting a transaction or a valuation of a past month afterwards changes the
balances of the accounts, but not the history: the chart stays wrong, with nothing to show it.

## What Changes

- The history is always computed from the ledger and the valuations; saved totals are no longer
  used.
- The table that holds them is removed. Nothing is lost: it only has computed values.

**Figures that will change:** past months in the chart of the overview, wherever they were out of
date.

Out of scope: totals that mix dollars and euros, and the projection.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `net-worth`: past months follow later corrections instead of keeping their first totals.

## Impact

- `core`: `services/networth.py`; the snapshot repository leaves the storage interface.
- `connectors`: a migration that drops `networth_snapshot`; the import from the first version no
  longer copies it.
- No change to the API or the pages.
