# Delta for Web Client

## ADDED Requirements

### Requirement: The same columns for stocks

The tables of trades and of events in dollars SHALL start with the same columns, in the same order: date, type, ticker, quantity, price, gross, costs or tax withheld, net, and realized gain. The table in dollars SHALL add the exchange rate and the net amount in euros.

#### Scenario: A purchase

- GIVEN a purchase of 10 shares at 20,00 €, with 1,00 € of costs
- THEN its gross amount is 200,00 € and its net amount, what was paid, is 201,00 €

#### Scenario: A sale

- GIVEN a sale of 4 shares at 30,00 €, with 1,00 € of costs
- THEN its gross amount is 120,00 € and its net amount, what was received, is 119,00 €

### Requirement: Typing a ticker

The ticker of a new entry SHALL be typed, with the existing ones of that currency suggested. A new ticker SHALL be created with the entry, and only if the entry is accepted.

#### Scenario: The first purchase

- GIVEN no tickers
- WHEN a purchase of `FDJ` is added
- THEN the ticker is created, and is suggested from then on

#### Scenario: A ticker in the other currency

- GIVEN `SOUN` in dollars
- WHEN a purchase of `SOUN` is added in the tab of euros
- THEN it is refused, with a message that says why
