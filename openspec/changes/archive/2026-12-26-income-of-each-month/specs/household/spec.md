# Delta for Household

## ADDED Requirements

### Requirement: Income of each month in the split

The split SHALL use the income in the payslip of each person for the month. Without one it is an estimate: the closest payslip, the earlier of two equally close or, without any payslip, the amounts of the person. For dates in several months, the incomes of all of them are added, whole.

#### Scenario: Before a raise

- GIVEN payslips of 2 000,00 € net in November and 2 500,00 € net in December
- WHEN the split of November is opened in December
- THEN the income is 2 000,00 €

#### Scenario: A month without a payslip

- GIVEN a payslip of March, and none of April
- THEN the split of April uses the one of March, and says that it is an estimate

#### Scenario: Two months

- GIVEN those payslips of November and December
- WHEN the split is asked for from 1 November to 31 December
- THEN the income is 4 500,00 €

### Requirement: Personal money by month

The system SHALL give the split of each of the last 12 complete months, beginning with the first one that has fixed costs. It is computed from the entries and payslips, never stored.

#### Scenario: An entry is corrected

- GIVEN the personal money of last month
- WHEN the amount of a fixed cost of that month is corrected
- THEN the personal money of that month changes with it
