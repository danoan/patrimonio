# Delta for Recurring Rules

## ADDED Requirements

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
