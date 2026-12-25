# The same columns for stocks in euros and in dollars

## Why

The two tables name and order the same information differently, and events in dollars do not record the
stock or the number of shares. Tickers cannot be created anywhere in the application, so a new
household cannot record any trade.

## What Changes

- Both tables, and the one on the page of each stock, start with the same columns: date, type, ticker,
  quantity, price, gross, costs or tax withheld, net, and realized gain. The table in dollars adds the
  exchange rate and the net amount in euros.
- Events in dollars have a quantity. Their price is calculated from the gross amount, which is what is
  kept, because brokers use prices with more than two decimals.
- The ticker is typed, with the existing ones suggested, and created if it is new. A ticker belongs to
  one currency.
- Events in dollars are listed newest first, like trades.
- The web API can create instruments (`POST /instruments`), and record and change the stock and the
  quantity of an event.

**Figures that will change:** none.

Out of scope: positions and realized gains in dollars, which need a decision on the shares withheld for
tax at vesting.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `investments`: tickers, and the quantity of events in dollars.
- `web-client`: the columns of stocks.

## Impact

- `connectors`: a migration adds the quantity, empty for existing events. Run `patrimonio db upgrade`.
- `core`, `web-api` and `web-client`.
