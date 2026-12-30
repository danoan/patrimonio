# A more plausible projection

## Why

The projection only repeats the recurring rules, so it is almost a straight line that goes up. Rules that ended, or that have not started, are applied every month. Money that moves without a rule, such as taxes paid from the savings, is ignored. Investments never grow, as their yearly return can only be set in the database. And a single line looks like a certainty.

## What Changes

- Each rule counts only from its first month to its last one.
- Irregular money, which moves without a rule, counts as the monthly average of the last 12 complete months. Entries with a tag chosen in the settings are left out.
- The expected yearly return of an account is set in its page. Without one, the account does not grow.
- There are three totals for each month: cautious, expected and optimistic.
- The overview says how much of the change comes from the rules, from irregular money and from returns.
- A help button explains how all of it is computed, with the figures in use.

Out of scope: balances in dollars, still added as if they were euros; the contributions made after the latest valuation of an account; and changes of a rule planned only in its notes.

**Figures that will change:** the projection, in the overview and in the CLI. No balance, total or entry changes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `net-worth`: how the projection is computed.
- `web-client`: how it is shown and explained, and where its settings are.

## Impact

- `core`: the projection, the expected return of an account, and the tag of exceptional entries.
- `web-api`: `GET /projection` answers an object instead of a list. New: `/accounts/{id}/expected-yield` and `/settings/exceptional-tag`.
- `web-client`: the overview, the page of an account and the settings.
- `cli`: `projection` shows the three totals.
- `mcp-server`: nothing, as it has no projection.
