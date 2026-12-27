# Delta for Transactions

## ADDED Requirements

### Requirement: Entries by account

The system SHALL give, for each account with entries among those chosen with the same limits as the list, the money that came in, the money that went out, the difference, and those entries, newest first. A transfer is in both of its accounts: out of one, into the other. Entries to resolve are included. With an account among the limits, only that one is given. The accounts are sorted by the difference, the largest first.

#### Scenario: A salary, the rent and savings

- GIVEN 3 000,00 € received in A, 1 000,00 € paid from A, and 500,00 € moved from A to B, all in March
- WHEN the entries of March are asked for by account
- THEN A has 3 000,00 € in, 1 500,00 € out and a difference of 1 500,00 €, with three entries
- AND B has 500,00 € in, with one entry

#### Scenario: Money lent

- GIVEN 200,00 € that left A and are still to be resolved
- THEN they are in what went out of A
