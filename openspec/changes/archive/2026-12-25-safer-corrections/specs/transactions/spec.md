# Delta for Transactions

## MODIFIED Requirements

### Requirement: Correcting a transaction

The date, amount, accounts, category, comment and tags of a transaction SHALL be editable. A change of accounts MUST be refused if it leaves none, or names one that does not exist.

#### Scenario: A wrong amount

- WHEN the amount of a transaction is corrected
- THEN the balances of its accounts reflect the new amount

#### Scenario: A wrong account

- GIVEN a transaction of 50,00 € paid from account A
- WHEN its account is corrected to B
- THEN the balance of A is 50,00 € higher, and that of B 50,00 € lower

#### Scenario: No account left

- GIVEN a transaction paid from account A to someone else
- WHEN account A is removed from it
- THEN it is refused, and the transaction stays the same
