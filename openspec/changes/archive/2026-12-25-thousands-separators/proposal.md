# Thousands separators in typed amounts

## Why

On leaving a field, the page turned `1.234,56` into `1,23` and `1 234,56` into `1,00`. The server
refuses these texts, but it received the wrong amount already.

## What Changes

- Amounts with thousands separators are accepted: `1.234,56`, `1,234.56` and `1 234,56`.
- On leaving a field, the page shows the amount as the server will read it. What is not an amount
  stays as typed, and is refused.
- A single comma or dot is still the decimal separator, so `1.234` becomes `1,23`.

**Figures that will change:** none of those stored.

Out of scope: quantities, percentages and exchange rates, which stay as typed.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `money`: how typed amounts are read.

## Impact

- `core`: reading amounts, also used by the terminal. `web-client`: amount fields.
