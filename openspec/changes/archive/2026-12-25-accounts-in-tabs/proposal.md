# Accounts in tabs

## Why

The Accounts page has a form above three tables, unlike the pages of settings and stocks, which have
tabs and add entries in the last row of their tables. The opening balance and date can only be typed in
that form: once the account is added, no page of the client lets them be corrected.

## What Changes

- One tab per account type, each with its own address: checking (shown first), savings, variable.
- Accounts are added in the last row of the table, with the type of the tab.
- The table also shows the opening date and the opening balance, which can be edited.
- The columns that need it have a tooltip.

**Figures that will change:** none.

Out of scope: the page of a single account, and showing amounts in the currency of the account (see
`add-brazilian-real`).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-client`: the Accounts page.

## Impact

- `web-client` only.
