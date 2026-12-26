# Recurring Rules Specification

## Purpose

Movements that repeat every month, such as rent, salaries and installments, and their posting to the ledger.

## Requirements

### Requirement: Rule details

A rule SHALL be `fixed` or `installment`, with a description, a positive amount, a day of the month from 1 to 28, and optionally accounts, category, tags, notes, and first and last month.

#### Scenario: Day 31

- WHEN a rule is created for day 31
- THEN it is refused

#### Scenario: Ends before it starts

- WHEN the last month is before the first
- THEN it is refused

### Requirement: Posting a rule

Posting a rule for a month SHALL create a transaction on the rule's day of that month, with the rule's amount, accounts, category and tags, and its description as comment.

#### Scenario: Rent

- GIVEN a rule for 800,00 € on day 5
- WHEN it is posted for `2026-03`
- THEN a transaction of 800,00 € is dated `2026-03-05`

### Requirement: Once per month

A rule MUST NOT be posted or skipped for a month in which it was already posted or skipped.

#### Scenario: Posted twice

- GIVEN a rule posted for `2026-03`
- WHEN it is posted again for `2026-03`
- THEN it is refused and no transaction is created

### Requirement: Skipping a month

Skipping a rule SHALL affect only that month, and create no transaction.

#### Scenario: The month after

- GIVEN a rule skipped for `2026-03`
- THEN it is pending for `2026-04`

### Requirement: Pending rules

A rule SHALL be pending for a month if it is active, the month is between its first and last months, it was neither posted nor skipped for it, and it has installments left. All pending rules of a month can be posted at once.

#### Scenario: Posting everything

- GIVEN three rules, one of them skipped for `2026-03`
- WHEN all pending rules of `2026-03` are posted
- THEN two transactions are created

### Requirement: Posting ahead

The system SHALL offer the current month and the next two for posting, with the number of rules pending in each.

#### Scenario: Next month

- WHEN the pending rules of next month are posted
- THEN those of the current month stay pending

### Requirement: Installments end by themselves

A rule with a number of installments SHALL stop being pending once that many were posted. If it has a first month, its last month is derived from that number.

#### Scenario: The last one

- GIVEN a rule with 3 installments, starting in `2026-01`
- THEN its last month is `2026-03`
- AND after 3 postings it is finished

### Requirement: Rules that start in the past

Creating a rule whose first month is past SHALL post it for each month before the current one, within its range.

#### Scenario: Started two months ago

- GIVEN the current month is `2026-05`
- WHEN a rule starting in `2026-03` is created
- THEN it is posted for `2026-03` and `2026-04`, and is pending for `2026-05`

### Requirement: Editing a rule

Changes to a rule SHALL apply to future postings only.

#### Scenario: The rent goes up

- GIVEN a rule for 800,00 € already posted for `2026-03`
- WHEN its amount becomes 850,00 €
- THEN the transaction of `2026-03` is still 800,00 €, and the next one is 850,00 €

### Requirement: Deleting a rule

Deleting a rule SHALL keep the transactions it posted, unless their deletion is asked for.

#### Scenario: By default

- WHEN a rule with two posted transactions is deleted
- THEN both remain, no longer linked to a rule

#### Scenario: With its transactions

- WHEN it is deleted together with its transactions
- THEN both are deleted

### Requirement: Finished rules

A rule SHALL be finished once its installments are used up, or once every month up to its last one is past, posted or skipped.

#### Scenario: The last month is posted

- GIVEN a rule whose last month is the current one
- WHEN it is posted for it
- THEN it is finished

### Requirement: Finishing a rule

Finishing a rule SHALL make the current month its last one, and skip that month if it was not posted. Months already posted ahead are kept, and the last of them is then the last month. A rule that is finished, or has not started, MUST be refused.

#### Scenario: Already paid this month

- GIVEN the current month is `2026-05`, and a rule posted for it
- WHEN the rule is finished
- THEN its last month is `2026-05`, and its transactions are kept

#### Scenario: Not posted this month

- GIVEN the current month is `2026-05`, and a rule still pending for it
- WHEN the rule is finished
- THEN it is no longer pending, and no transaction is created

#### Scenario: Posted ahead

- GIVEN the current month is `2026-05`, and a rule posted for `2026-07`
- WHEN the rule is finished
- THEN its last month is `2026-07`

### Requirement: Posting some of the pending rules

It SHALL be possible to post some of the pending rules of a month at once, each with an amount for that month. The rules keep their own amounts, and those left out stay pending. If one of them is not pending, nothing SHALL be posted.

#### Scenario: A higher bill

- GIVEN a pending rule of 92,00 €
- WHEN it is posted for `2026-03` with 95,50 €
- THEN the transaction is of 95,50 €, and the rule is still of 92,00 €
