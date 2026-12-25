# Add the Brazilian real

## Why

The household needs accounts in Brazilian reais. Today an account is in euros or dollars, and the web
pages show even the dollar ones with `€`.

## What Changes

- An account can be in `BRL`.
- Everything in an account is in its currency: opening balance, valuations and movements. So a
  transaction or a recurring rule between accounts in different currencies is refused.
- Every amount of an account is shown in the currency of the account, in the pages and in the CLI:
  balance, statement, valuations, and the transactions and recurring rules that use it.

**Figures that will change:** none in value, until an account in reais is added. Amounts of dollar accounts will show `$` instead of `€`
in the pages.

Out of scope:

- Converting between currencies in the totals. A balance in another currency is still added as if it
  were in euros (a known gap of `net-worth`): R$ 1.000,00 in an account that counts toward the
  totals adds 1 000,00 € to the net worth.
- Showing amounts converted to another currency in the web client, without storing anything. This is
  an idea for a later change.
- Transfers between currencies as a single operation. Such a transfer is recorded as two transactions:
  the amount that leaves one account, and the amount that enters the other.
- Shares and equity in reais.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `accounts`: `BRL` is a valid currency, and everything in an account is in its currency.
- `transactions`, `recurring-rules`: both accounts have to be in the same currency.
- `money`: how reais are shown.

## Impact

- `core`: the list of currencies, a format for reais, and the check that currencies match.
- `web-client`: every page that shows amounts of an account, and the labels that say `(€)`.
- `cli`: lists and statements.
- No migration: the database does not restrict the currency.
