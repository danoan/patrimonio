# Net Worth Specification

## Purpose

The household's total wealth: now, in each past month, and as projected.

Known gaps, not intended behavior, each to be settled by a change:

- Totals add balances in USD to those in EUR as if one dollar were one euro.
- The projection of an account with valuations starts from the latest one, without what was
  contributed or withdrawn since.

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

The system SHALL project the totals month by month, 24 months ahead by default, from what is recorded up to the end of the current month. Each month adds the expected returns, the entries already recorded in it, the opening balance of the accounts that open in it, the irregular money, and the active recurring rules neither posted nor skipped for it. A rule counts from its first month to its last one, and until its installments run out.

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

#### Scenario: A finished rule

- GIVEN a rule that ended this month
- THEN it does not affect the projection

#### Scenario: A rule that starts later

- GIVEN a rule whose first month is in three months
- THEN it affects the projection from that month on

### Requirement: Irregular money in the projection

The projection SHALL add to each month the average of what came into and went out of each account without a recurring rule, in the last 12 complete months, counted from the first of them that has an entry. Entries with the tag of exceptional entries, if one is chosen, SHALL be left out.

#### Scenario: Taxes paid from the savings

- GIVEN entries in the last 4 months only, one of them a payment of 400,00 € from the savings, without a rule
- THEN the projection takes 100,00 € from the savings each month

#### Scenario: An exceptional payment

- GIVEN the same payment, with the tag of exceptional entries
- THEN the projection does not count it

#### Scenario: This month

- WHEN an entry without a rule is recorded this month
- THEN it changes the balance the projection starts from, and not the average

### Requirement: Expected return of an account

An account SHALL have an expected yearly return between 0 % and 100 %, of 0 % until one is set. Each projected month adds a twelfth of it, over the balance of the month before. A negative balance has no return.

#### Scenario: One month

- GIVEN a savings account with 1 200,00 € and an expected return of 12 %
- THEN the projection shows 1 212,00 € next month

### Requirement: Range of the projection

Each projected month SHALL have a cautious and an optimistic total around the expected one. They are further apart the more the irregular money varied from one month to another, the further ahead the month is and the fewer past months there are. They also count half of each return less, and half of it more.

#### Scenario: Nothing varied

- GIVEN no irregular money and no expected returns
- THEN the three totals are the same

#### Scenario: Irregular months

- GIVEN past months in which the irregular money was not the same
- THEN the range of the second month is wider than that of the first one

### Requirement: What the projected change is made of

The projection SHALL say how much of the change up to its last month comes from the recurring rules, from irregular money, from returns, and from what is already recorded in later months. With the total it starts from, they add up to the expected total of the last month.

#### Scenario: Two sources

- GIVEN a savings account with 1 000,00 €, a rule that adds 100,00 € per month, and no returns
- WHEN 12 months are projected
- THEN 1 200,00 € come from the rules, and nothing from the returns
