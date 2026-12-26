# Fewer columns for fixed rules

## Why

Fixed rules and installments have the same columns, though a fixed rule has no progress and most have no
end.

## What Changes

- The tables of fixed rules show the first month instead of the period, and neither the day nor the
  progress. The last month, if any, is in the tooltip of the first.
- The day of a rule is changed in its settings (the gear), as the table no longer has it. Installments
  can still change it in their table too.

**Figures that will change:** none.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-client`: the tables of recurring rules.

## Impact

- `web-client` only.
