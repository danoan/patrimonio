# Delta for Investments

## ADDED Requirements

### Requirement: Totals of stocks in euros

The system SHALL compute, for the stocks in euros, the amount invested (average cost of the shares held), their current value, the unrealized gain (value minus invested) and the realized gain of every sale, including those of stocks no longer held. While a stock held has no price, the value and the unrealized gain SHALL be unknown.

#### Scenario: Shares held, and shares sold

- GIVEN 10 shares held with an average cost of 20,00 € and a price of 18,00 €, and another stock sold entirely with a gain of 15,00 €
- THEN 200,00 € are invested, worth 180,00 €, with an unrealized loss of 20,00 € and a realized gain of 15,00 €

#### Scenario: A price is missing

- GIVEN two stocks held, one of them without a price
- THEN the value and the unrealized gain are unknown, and the ticker without a price is named
