# Delta for Net Worth

## MODIFIED Requirements

### Requirement: Monthly history

The system SHALL report the totals at the end of each month, from the month of the first account or transaction to the current one, which is as of today, always computed from the ledger and valuations as they are now.

#### Scenario: Nothing recorded yet

- GIVEN no accounts and no transactions
- THEN the history is empty

#### Scenario: The current month

- WHEN a transaction dated this month is recorded
- THEN the current month of the history includes it from its date on

#### Scenario: Same as the total

- GIVEN entries dated later this month
- THEN the last month of the history is equal to the current grand total

#### Scenario: A transaction added to a past month

- GIVEN a savings account and a history already shown
- WHEN 50,00 € received two months ago are recorded
- THEN that month and the following ones go up by 50,00 €

#### Scenario: A past valuation is corrected

- GIVEN a history already shown, with a valuation of 1 000,00 € two months ago and none since
- WHEN it is corrected to 1 050,00 €
- THEN that month and the following ones go up by 50,00 €

#### Scenario: A deactivated account

- GIVEN a savings account that held 500,00 € last month
- WHEN it is deactivated
- THEN last month still includes the 500,00 €, and the current month does not

## REMOVED Requirements

### Requirement: Past months are computed once

**Reason**: Later corrections to a past month never reached the history.

**Migration**: None needed. The saved totals are computed values and are discarded.
