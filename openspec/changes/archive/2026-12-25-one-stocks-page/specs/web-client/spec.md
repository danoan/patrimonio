# Delta for Web Client

## ADDED Requirements

### Requirement: Stocks in one page

The Stocks page SHALL have a tab for euros, shown first, and one for dollars, each with its own address. Amounts in the two currencies are not added up.

#### Scenario: The former address

- WHEN `/stocks-usd` is opened
- THEN the Stocks page opens on the tab of dollars

### Requirement: Trades in the table

The tab of euros SHALL show the open positions and, below them, the trades of every stock, the newest first. Trades SHALL be added in the last row of their table, in the same way as people. The realized gain is calculated, so it has no input.

#### Scenario: A sale

- GIVEN 10 shares bought at 20,00 € with 1,00 € of costs
- WHEN a sale of 4 shares at 30,00 €, with 1,00 € of costs, is added in the last row
- THEN the position shows 6 shares, and the sale is in the table with 38,60 € realized

#### Scenario: Selling more than what is held

- GIVEN 6 shares held
- WHEN a sale of 7 is added
- THEN a message says that it is not possible, and the row keeps what was typed
