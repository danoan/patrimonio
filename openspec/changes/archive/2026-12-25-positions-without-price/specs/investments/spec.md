# Delta for Investments

## MODIFIED Requirements

### Requirement: Prices

Prices SHALL be entered by hand, at most one per instrument and day. The latest one gives the unrealized gain of a position: price minus average cost, times the quantity. Until one is entered, the price, value and gain of the position are unknown, and MUST NOT be shown as zero or as a loss.

#### Scenario: Corrected on the same day

- GIVEN a price entered today
- WHEN another one is entered today
- THEN it replaces the first

#### Scenario: No price yet

- GIVEN a first purchase of a stock, and no price
- THEN its position shows the quantity and the average cost, and "—" as price, value and gain

#### Scenario: A worthless stock

- GIVEN 10 shares with an average cost of 20,00 €
- WHEN 0,00 € is entered as the price
- THEN the position shows a loss of 200,00 €
