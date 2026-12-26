# Net Worth Specification

## Purpose

The household's total wealth: now, in each past month, and as projected from the recurring rules.

Known gaps, not intended behavior, each to be settled by a change:

- Totals add balances in USD to those in EUR as if one dollar were one euro.
- The projection ignores the first and last months of a rule: it applies rules that have ended or
  not yet started.
- Expected yields can only be set directly in the database.

## Requirements

### Requirement: Totals by tier

The system SHALL report the sum of the balances of active accounts for each tier, and their grand total. Checking accounts are left out: money only passes through them.

#### Scenario: A checking account

- GIVEN a savings account with 1 000,00 € and a checking account with 200,00 €
- THEN the grand total is 1 000,00 €

### Requirement: Monthly history

The system SHALL report the totals at the end of each month, from the month of the first account or transaction to the current one, which is as of today.

#### Scenario: Nothing recorded yet

- GIVEN no accounts and no transactions
- THEN the history is empty

#### Scenario: The current month

- WHEN a transaction dated this month is recorded
- THEN the current month of the history includes it from its date on

#### Scenario: Same as the total

- GIVEN entries dated later this month
- THEN the last month of the history is equal to the current grand total

### Requirement: Past months are computed once

The totals of a past month SHALL be computed the first time the history is asked for, then kept and reused.

#### Scenario: A transaction added to a past month

- GIVEN a history already shown
- WHEN a transaction dated in a past month is recorded
- THEN that month still shows its earlier total

### Requirement: Projection

The system SHALL project the totals month by month, 24 months ahead by default, starting from what is recorded up to the end of the current month. Each month, every account with an expected annual yield grows by a twelfth of it, then the entries already recorded in it, and the opening balance of the accounts that open in it, are added, and the active recurring rules neither posted nor skipped for it are applied. A rule with a number of installments stops when they run out.

#### Scenario: Saving every month

- GIVEN a savings account with 1 000,00 € and a rule that adds 100,00 € per month
- THEN the projection shows 1 100,00 € next month and 1 200,00 € the month after

#### Scenario: Installments left

- GIVEN a rule with 3 installments, 2 of them posted
- THEN it affects only the first projected month

#### Scenario: Next month was already posted

- GIVEN a savings account with 1 000,00 €, and a rule that adds 100,00 € per month, already posted for next month
- THEN the projection shows 1 100,00 € next month and 1 200,00 € the month after

#### Scenario: Next month is skipped

- GIVEN the same account and rule, skipped for next month
- THEN the projection shows 1 000,00 € next month and 1 100,00 € the month after
