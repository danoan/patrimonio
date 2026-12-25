# Add US stock events in the table

## Why

Vestings and sales are recorded with a form above the table, whose fields repeat its columns. People
are already added in the last row of their table. The form also suggests 1.08 as the exchange rate,
which is dollars per euro, while the application needs euros per dollar.

## What Changes

- The last row of the table of events adds one, exactly as in the table of people.
- The form above the table is gone.
- The example rate is 0.92, and a tooltip says that it is in euros per dollar.

**Figures that will change:** none. Events already recorded keep their rate.

Out of scope: the page of stocks in euros, and refusing a rate that looks inverted.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-client`: how US stock events are added.

## Impact

- `web-client` only.
