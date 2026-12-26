# Cards for the stocks in euros

## Why

The tab of dollars starts with cards of its totals. The tab of euros has none, so the total value and
gain have to be added up by hand.

## What Changes

- The tab of euros starts with four cards: total invested, current value, unrealized gain and realized
  gain.
- If a stock held has no price, the value and the unrealized gain are shown as "—", with its ticker.
- The web API gives these totals (`GET /positions/totals`).

**Figures that will change:** none.

Out of scope: the tax reserved for the gains, and adding these totals to the net worth.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `investments`: totals of the stocks in euros.
- `web-client`: the cards.

## Impact

- `core`, `web-api` and `web-client`. No migration.
