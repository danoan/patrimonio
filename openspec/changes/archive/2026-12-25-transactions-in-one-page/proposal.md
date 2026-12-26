# Transactions in one page

## Why

Transactions and the recurring rules that create them are in two pages, so applying the rules and
looking at the result means going from one to the other. Both pages are also laid out differently from
those of accounts and stocks.

## What Changes

- One page, Transactions, with a tab for the entries (shown first) and one for the recurring rules.
- The notice of pending rules is above the tabs. Applying them updates the entries.
- Entries are added in a row of their table. It is the first one, not the last, as the table is long,
  divided into pages, and starts with the newest entries.
- The tabs "List" and "By account" of the rules become a choice inside their tab: group by nothing, or by
  account.
- After adding an entry, the dates chosen in the filter still apply.
- The former address of the recurring rules opens their tab. Its `to_account` parameter, which no page
  used, is removed.

**Figures that will change:** none.

Out of scope: adding rules in a row, as they have too many fields.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-client`: the pages of transactions and of recurring rules.

## Impact

- `web-client` only.
