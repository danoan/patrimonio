# Delta for Web Client

## ADDED Requirements

### Requirement: Cards of the stocks in euros

The tab of euros SHALL start with a card for each of its totals, in the same style as the tab of dollars.

#### Scenario: Entering a price

- GIVEN a stock without a price, so that two cards show "—" and its ticker
- WHEN its price is entered in the table of positions
- THEN the cards show the value and the gain, without reloading the page
