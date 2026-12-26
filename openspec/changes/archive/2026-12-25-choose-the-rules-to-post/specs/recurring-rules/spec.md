# Delta for Recurring Rules

## ADDED Requirements

### Requirement: Posting some of the pending rules

It SHALL be possible to post some of the pending rules of a month at once, each with an amount for that month. The rules keep their own amounts, and those left out stay pending. If one of them is not pending, nothing SHALL be posted.

#### Scenario: A higher bill

- GIVEN a pending rule of 92,00 €
- WHEN it is posted for `2026-03` with 95,50 €
- THEN the transaction is of 95,50 €, and the rule is still of 92,00 €
