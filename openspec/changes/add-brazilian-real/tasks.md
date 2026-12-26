# Tasks

## 1. Core

- [ ] 1.1 Accept `BRL` as a currency, and test it
- [ ] 1.2 Add the format for reais, and one function that formats an amount in a given currency, with
      tests for each currency

- [ ] 1.3 Refuse transactions, and new or changed rules, between accounts in different currencies, and
      changes of currency that would cause one, with a test for each

## 2. Interfaces

- [ ] 2.1 Offer `BRL` when adding or editing an account, in the pages and in the CLI
- [ ] 2.2 Show amounts in the currency of their account in the account list, statement, valuations,
      transactions and recurring rules, and in the CLI, with a test for each
- [ ] 2.3 Remove `(€)` from the labels of amounts that may be in another currency, in both languages

## 3. Finish

- [ ] 3.1 Remove the known gaps from the Purpose of the `accounts` and `transactions` specs, and update the currencies in
      `CLAUDE.md`
- [ ] 3.2 Mention reais in the known gap of the `net-worth` spec about totals
- [ ] 3.3 Run the checks of `CLAUDE.md`
- [ ] 3.4 List the existing transfers between currencies in the real data, with the user
