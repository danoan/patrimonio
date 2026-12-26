# Delta for Transactions

## MODIFIED Requirements

### Requirement: Recording a transaction

A transaction SHALL have a date, a positive amount and at least one account: the one the money leaves, the one it enters, or both for a transfer, which MUST then be in the same currency. A missing side means money from or to outside the household. Category, comment and tags are optional.

#### Scenario: A transfer

- WHEN 50,00 € are recorded from `CC` to `SAV`
- THEN `CC` goes down by 50,00 € and `SAV` goes up by 50,00 €

#### Scenario: No account

- WHEN a transaction is recorded with neither account
- THEN it is refused

#### Scenario: An amount that is not positive

- WHEN the amount is zero or negative
- THEN it is refused

#### Scenario: Accounts in different currencies

- WHEN a transaction is recorded from an account in `EUR` to one in `BRL`
- THEN it is refused, and the message says that the currencies differ
