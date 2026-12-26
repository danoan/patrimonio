# Entries to resolve

## Why

In the Transactions page, "pending" means two things: recurring rules not yet applied this month, and
entries tracked until they are resolved. The table of the latter also takes up space above the entries
when it is empty, as do the empty tables of recurring rules.

## What Changes

- The table of tracked entries, and the mark on them, are called "To resolve" instead of "Pending",
  with a tooltip that says what they are.
- That table, and those of recurring rules, are shown only if they have something in them.

**Figures that will change:** none.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-client`: the Transactions page.

## Impact

- `web-client` only. The web API still calls these transactions pending.
