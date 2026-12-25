# Value only variable accounts

## Why

Any account becomes valued as soon as a monthly valuation is recorded on it. Nothing says so in
advance, and one recorded by mistake, on a checking account for example, freezes the balance:
transactions no longer change it. The type `variable` was meant to mark the accounts that follow the
market, but has no effect today.

## What Changes

- The type `variable` marks an account as valued. Valuations can only be recorded on such accounts.
- A `variable` account without valuations yet keeps using its ledger balance.
- The type of an account with valuations cannot be changed: they have to be deleted first.
- The page of an account shows the monthly valuation section only if it is `variable`.
- When the database is upgraded, accounts of another type that already have valuations become
  `variable`, so that their balance stays the same.

**Figures that will change:** no balance. A *checking* account with valuations would start to count
toward the net worth, as only checking accounts are left out of it.

Out of scope: transactions recorded after a valuation still do not change the balance until the next
one.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `accounts`: the type decides whether an account can be valued.
- `web-client`: where the valuation section appears.

## Impact

- `core`: recording a valuation, and changing the type of an account.
- `connectors`: a migration that changes the type of accounts with valuations; the import from the
  first version does the same.
- `web-client`: the page of an account.
