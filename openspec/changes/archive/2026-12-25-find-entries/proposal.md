# Find entries

## Why

With over a thousand entries, they can only be found by their dates. Salaries and restaurants look the
same, and each spelling of a category makes another one.

## What Changes

- Entries can be searched, and limited to a category and an account, along with the dates.
- The table opens on the current month. All dates are one click away.
- Amounts have a sign and a color for money that comes in or goes out. Transfers between accounts have
  neither.
- Categories and tags already in use are offered while typing.
- When an entry is added that the dates or filters leave out, the notification says so.

**Figures that will change:** none.

Out of scope: totals of the entries found, and searching the entries to resolve.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `transactions`: filters of the list, and the list of categories.
- `web-client`: the tab of entries.

## Impact

- `core` (`TxnFilter` in the storage interface), `connectors`, `web-api` (`text`, `category` and
  `account_id` in `GET /transactions`, and `GET /transactions/categories`) and `web-client`. No change
  to the database.
