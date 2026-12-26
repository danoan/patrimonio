# Safer corrections

## Why

Deleting a rule asks two questions in a row, and "Cancel" in the second one still deletes it. An entry
with the wrong account can only be deleted and added again.

## What Changes

- One dialog to delete a rule, with the three choices named: the rule only, the rule and its entries, or
  nothing.
- The accounts of an entry can be changed, in the table of entries and in the API. An entry keeps at
  least one.

**Figures that will change:** none by themselves. Changing the account of an entry moves its amount
between the balances of both accounts.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `transactions`: the accounts of a transaction can be corrected.
- `web-client`: deleting a rule, and the accounts in the table of entries.

## Impact

- `core`, `web-api` (two more fields in `PATCH /transactions/{id}`) and `web-client`.
