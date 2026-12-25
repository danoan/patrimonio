# Delta for Recurring Rules

## MODIFIED Requirements

### Requirement: Rule details

A rule SHALL be `fixed` or `installment`, with a description, a positive amount, a day of the month from 1 to 28, and optionally accounts, category, tags, notes, and first and last month. If it has two accounts, they MUST be in the same currency.

#### Scenario: Day 31

- WHEN a rule is created for day 31
- THEN it is refused

#### Scenario: Ends before it starts

- WHEN the last month is before the first
- THEN it is refused

#### Scenario: Accounts in different currencies

- WHEN a rule is created, or changed, to go from an account in `EUR` to one in `BRL`
- THEN it is refused, and the message says that the currencies differ
