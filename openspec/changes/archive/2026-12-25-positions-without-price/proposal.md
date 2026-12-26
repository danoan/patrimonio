# Positions without a price

## Why

A stock without a recorded price counts as worth 0,00 €, so a purchase of 201,00 € shows a loss of
201,00 € until its price is entered. Clicking on that price and leaving the cell also recorded a zero.

## What Changes

- Until a price is entered, the price, value and gain of a position are unknown, and shown as "—".
- Leaving an empty cell without typing anything records nothing.
- In the web API, `current_price_cents`, `unrealized_cents` and `price_cents` are null in that case,
  instead of zero.

**Figures that will change:** the value and gain of positions whose price was never entered.

Out of scope: fetching prices from the internet.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `investments`: positions without a price.

## Impact

- `core`, `web-api` and `web-client`. No migration.
