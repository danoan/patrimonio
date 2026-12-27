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

The system SHALL list transactions newest first, in pages, optionally limited to those between two dates (inclusive), with a text in their comment, category, tags or notes in any case, of a category, with a tag, and of an account on either side. All the limits given apply together. Pending ones are listed apart, not in the pages, unless they are asked for.

#### Scenario: A page past the end

- GIVEN two pages of transactions
- WHEN page 9 is asked for
- THEN the second page is returned

#### Scenario: Groceries of an account

- GIVEN groceries paid from accounts A and B
- WHEN the category "Groceries" and account A are asked for
- THEN only the groceries paid from A are listed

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

### Requirement: Categories in use

The system SHALL list the distinct categories of transactions and recurring rules.

#### Scenario: Only in a rule

- GIVEN a rule with the category "Housing", not posted yet
- THEN "Housing" is in the list

### Requirement: Who created an entry

An entry created by an agent SHALL keep the name and the client id of that agent, also after it is revoked. The agent MUST NOT be able to choose them.

#### Scenario: The agent was revoked

- GIVEN an entry created by the agent "Claude Code"
- WHEN that agent is revoked
- THEN the entry still says that "Claude Code" created it

### Requirement: Groups of categories

Every category SHALL belong to one group: `savings`, `expenses` or `leisure`. It is `expenses` unless another one was chosen.

#### Scenario: A new category

- WHEN an entry is recorded with a category never used before
- THEN that category is in `expenses`

#### Scenario: Choosing a group

- GIVEN entries of "Travel" in several months
- WHEN `leisure` is chosen for "Travel"
- THEN all of them count in `leisure`, past ones included
