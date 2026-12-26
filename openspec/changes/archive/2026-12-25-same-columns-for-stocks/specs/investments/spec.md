# Delta for Investments

## ADDED Requirements

### Requirement: Tickers

A stock SHALL be identified by a unique ticker, in capital letters, and SHALL have one currency.

#### Scenario: The same ticker twice

- GIVEN the ticker `ABC`
- WHEN `abc` is created
- THEN it is refused

## MODIFIED Requirements

### Requirement: Equity in dollars

For each vesting or sale of equity in dollars, the system SHALL keep the stock, the number of shares, the gross and net amounts and that event's exchange rate, and compute the price per share (gross divided by quantity), the tax withheld (gross minus net) and the net amount in euros. The stock and the number of shares may be missing in older events.

#### Scenario: A vesting

- GIVEN 1 000,00 $ gross, 600,00 $ net and a rate of 0,90 € per dollar
- THEN 400,00 $ were withheld and the net amount is 540,00 €

#### Scenario: The price per share

- GIVEN 1 000,00 $ gross for 7 shares
- THEN the price is 142,86 $, and the gross amount is still 1 000,00 $

#### Scenario: An older event

- GIVEN an event without a number of shares
- THEN its price is unknown, and its amounts are the same as before
