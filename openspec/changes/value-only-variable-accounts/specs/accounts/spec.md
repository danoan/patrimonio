# Delta for Accounts

## MODIFIED Requirements

### Requirement: Balance from a valuation

An account of type `variable` SHALL be a valued one: once it has a recorded valuation, its balance is the one of the latest month recorded, up to the current one, whatever the ledger says, and transactions do not change it until another valuation is recorded. Until the first one, its balance comes from the ledger.

#### Scenario: An investment that gained value

- GIVEN an account of type `variable` that received 1 000,00 €
- WHEN a balance of 1 100,00 € is recorded for this month
- THEN its balance is 1 100,00 €

#### Scenario: A deposit after the valuation

- GIVEN an account with a valuation of 1 100,00 € for this month
- WHEN it receives 200,00 €
- THEN its balance is still 1 100,00 €

#### Scenario: No valuation yet

- GIVEN an account of type `variable` without valuations, which received 1 000,00 €
- THEN its balance is 1 000,00 €

#### Scenario: The valuation is deleted

- GIVEN an account whose only valuation is deleted
- THEN its balance comes from the ledger again

#### Scenario: A valuation of a later month

- GIVEN an account of type `variable` with a valuation of 1 100,00 € for this month
- WHEN 1 200,00 € are recorded for next month
- THEN its balance is still 1 100,00 €

### Requirement: Monthly valuations

The system SHALL accept valuations only for accounts of type `variable`, and keep at most one per account and month, not negative. Recording a month again replaces it.

#### Scenario: Correcting a month

- GIVEN a valuation of 1 000,00 € for `2026-03`
- WHEN 1 050,00 € are recorded for `2026-03`
- THEN only the 1 050,00 € remain

#### Scenario: A checking account

- WHEN a valuation is recorded for an account of type `checking`
- THEN it is refused, and its balance does not change

## ADDED Requirements

### Requirement: Changing the type of a valued account

The system MUST NOT change the type of an account that has valuations.

#### Scenario: Valuations remain

- GIVEN an account of type `variable` with a valuation
- WHEN its type is changed to `savings`
- THEN it is refused, and the message says that its valuations have to be deleted first

#### Scenario: All valuations were deleted

- GIVEN an account of type `variable` without valuations
- WHEN its type is changed to `savings`
- THEN it is accepted
