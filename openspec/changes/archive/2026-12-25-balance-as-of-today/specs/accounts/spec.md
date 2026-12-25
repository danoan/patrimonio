# Delta for Accounts

## MODIFIED Requirements

### Requirement: Balance from the ledger

The balance of an account without valuations SHALL be computed, never stored: opening balance, plus everything received, minus everything sent, counting only what is dated up to today.

#### Scenario: Money in and out

- GIVEN an account opened with 100,00 €
- WHEN 50,00 € come in and 30,00 € go out
- THEN its balance is 120,00 €

#### Scenario: Next month's rent

- GIVEN an account with 1 000,00 €
- WHEN a rent of 800,00 € dated next month is recorded
- THEN its balance is still 1 000,00 €, and is 200,00 € from that date on

### Requirement: Balance from a valuation

An account SHALL count as valued while it has at least one recorded valuation. Nothing else marks it as such: any account can be valued, whatever its type or tier. Its balance is then the one of the latest month recorded, up to the current one, whatever the ledger says, and transactions do not change it until another valuation is recorded.

#### Scenario: An investment that gained value

- GIVEN an account that received 1 000,00 €
- WHEN a balance of 1 100,00 € is recorded for this month
- THEN its balance is 1 100,00 €

#### Scenario: A deposit after the valuation

- GIVEN an account with a valuation of 1 100,00 € for this month
- WHEN it receives 200,00 €
- THEN its balance is still 1 100,00 €

#### Scenario: No valuation yet

- GIVEN an account of type `variable` without valuations
- THEN its balance comes from the ledger

#### Scenario: The valuation is deleted

- GIVEN an account whose only valuation is deleted
- THEN its balance comes from the ledger again

#### Scenario: A valuation of a later month

- GIVEN an account with a valuation of 1 100,00 € for this month
- WHEN 1 200,00 € are recorded for next month
- THEN its balance is still 1 100,00 €

### Requirement: Gain of a valued account

For an account with valuations, the system SHALL report the unrealized gain: the latest valuation minus what was put in, net of what was taken out, both up to today. It is also given as a percentage if that net amount is positive.

#### Scenario: A gain

- GIVEN 1 000,00 € put in and a latest valuation of 1 100,00 €
- THEN the gain is 100,00 €, or 10,0 %

## ADDED Requirements

### Requirement: Balance with later entries

If entries dated after today change the balance of an account without valuations, the system SHALL also report its balance with all of them.

#### Scenario: Rules posted ahead

- GIVEN an account with 1 000,00 € and a rent of 800,00 € dated next month
- THEN its balance is 1 000,00 €, and 200,00 € with later entries
