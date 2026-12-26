# Finish a fixed rule

## Why

A fixed payment that stops, such as a gym membership, can only be deleted, which unlinks its
transactions from it. Its last month can only be given when it is created.

## What Changes

- A button on each active fixed rule finishes it: its period then goes from its first month to the
  current one, and it moves to the finished rules.
- If the current month was not posted, it is skipped. The confirmation says so.
- A rule is finished as soon as its last month is posted or skipped, instead of a month later.
- The finished fixed rules show their last month.

**Figures that will change:** the totals by account of the recurring rules leave out a rule as soon as
its last month is posted.

Out of scope: changing the last month in another way, and reopening a finished rule.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `recurring-rules`: finishing a rule, and when it is finished.
- `web-client`: the button, and the last month.

## Impact

- `core`, `web-api` (`POST /recurring-rules/{id}/finish`) and `web-client`. No change to the database.
