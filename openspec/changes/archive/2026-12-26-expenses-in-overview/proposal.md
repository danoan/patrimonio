# Expenses in the overview

## Why

The overview shows how much there is, but not where the money goes. Now that entries have
detailed categories, the expenses of a month can be compared at a glance.

Its charts name only some of their months, and give the amounts of the first and the last one.

## What Changes

- The overview shows the expenses of a month by category, as bars from the largest to the smallest,
  with the total. It starts with the current month, and others can be chosen. Each category leads to
  its entries of that month.
- Both charts of the overview tell the month and the amount of the point under the mouse, or chosen
  with the arrow keys.
- The recent entries leave the overview: they are in the Transactions page.
- The monthly detail leaves the projection: the chart gives the total of each month.
- The totals of entries no longer fail if one of them has no account, which a recurring rule without
  accounts can create. Without this, one such entry would close the overview.

**Figures that will change:** none.

Out of scope: refusing to post a rule without accounts, and the expenses of several months in one
chart.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-client`: what the overview shows.
- `agents`: the totals include entries without accounts.

## Impact

- `core`: `services/summary.py`.
- `web-client`: the overview, its charts and texts.
- No change to the API: it already gives the totals by category.
