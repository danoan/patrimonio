# Transactions Specification

## Purpose

The ledger: every movement of money, and the follow-up of those that expect something in return, such as money lent.

Known gap, not intended behavior, to be settled by a change:

- A transaction or a recurring rule between accounts in different currencies is accepted, with the
  same amount for both: 50,00 € sent to an account in dollars arrive as $50.00.

## Requirements

### Requirement: Recording a transaction

A transaction SHALL have a date, a positive amount and at least one account: the one the money leaves, the one it enters, or both for a transfer. A missing side means money from or to outside the household. Category, comment and tags are optional.

#### Scenario: A transfer

- WHEN 50,00 € are recorded from `CC` to `SAV`
- THEN `CC` goes down by 50,00 € and `SAV` goes up by 50,00 €

#### Scenario: No account

- WHEN a transaction is recorded with neither account
- THEN it is refused

#### Scenario: An amount that is not positive

- WHEN the amount is zero or negative
- THEN it is refused

### Requirement: Account statement

The system SHALL list an account's transactions from oldest to newest, each with the running ledger balance after it, starting from the opening balance.

#### Scenario: Running balance

- GIVEN an account opened with 100,00 €, which then received 50,00 € and sent 30,00 €
- THEN the statement shows 150,00 €, then 120,00 €

### Requirement: Correcting a transaction

The date, amount, category, comment and tags of a transaction SHALL be editable. Its accounts are not: it has to be deleted and recorded again.

#### Scenario: A wrong amount

- WHEN the amount of a transaction is corrected
- THEN the balances of its accounts reflect the new amount

### Requirement: Deleting a transaction

Deleting a transaction SHALL delete its notes and clear every reference to it.

#### Scenario: It resolved another one

- GIVEN a tracked transaction resolved by pairing it with a second one
- WHEN the second one is deleted
- THEN the first one is unresolved again

#### Scenario: It came from a recurring rule

- GIVEN a transaction posted by a rule for a month
- WHEN it is deleted
- THEN the rule still counts as posted for that month and is not posted again

### Requirement: Tracking until resolved

A transaction SHALL be markable as needing resolution. It is pending until it is paired with another transaction or given a resolution note, and becomes pending again if that is undone.

#### Scenario: Money lent comes back

- GIVEN a pending transaction for money lent
- WHEN it is paired with the transaction that returned it
- THEN it is no longer pending

#### Scenario: Paired with itself

- WHEN a transaction is paired with itself
- THEN it is refused

#### Scenario: Neither pair nor note

- WHEN it is resolved with neither
- THEN it is refused

### Requirement: Listing transactions

The system SHALL list transactions newest first, in pages, optionally between two dates (inclusive). Pending ones are listed apart, not in the pages.

#### Scenario: A page past the end

- GIVEN two pages of transactions
- WHEN page 9 is asked for
- THEN the second page is returned

### Requirement: Searching transactions

The system SHALL find transactions whose comment, category or date contains a text, ignoring upper and lower case, accented letters included.

#### Scenario: Accented letters

- GIVEN a transaction with the comment `Água e Pão`
- WHEN `água` is searched
- THEN it is found

### Requirement: Notes on a transaction

A transaction SHALL accept any number of dated notes, listed newest first.

#### Scenario: A blank note

- WHEN a note with only spaces is added
- THEN it is refused
