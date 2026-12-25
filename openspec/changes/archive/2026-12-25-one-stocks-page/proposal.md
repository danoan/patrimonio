# One page for stocks

## Why

Stocks in euros and in dollars have a page each, which look different. Trades in euros are recorded
with a form above the positions, and can only be seen one stock at a time.

## What Changes

- One Stocks page, with a tab for euros and one for dollars. The sidebar has one entry instead of two,
  and the former address of the page in dollars opens its tab.
- The tab of euros shows the positions and, below, the trades of every stock. The last row of the
  trades adds one, exactly as in the table of people. The form is gone.
- The tab of dollars shows what its page did.
- The web API lists the trades of every stock (`GET /trades`).

**Figures that will change:** none.

Out of scope: a single table for both, since events in dollars have no number of shares. Recording it,
to show these shares as positions with a value, is a possible next step.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-client`: how stocks are shown, and how trades are added.

## Impact

- `core` and `web-api`: listing all trades. `web-client`: the pages of stocks.
