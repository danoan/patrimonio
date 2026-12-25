# Investments Specification

## Purpose

Shares bought and sold, the tax to set aside on gains, and equity received in dollars.

PFU is the French flat tax on capital gains.

Known gap: instruments can only be created directly in the database.

## Requirements

### Requirement: Average cost

The cost of a position SHALL be the weighted average of its purchases, order costs included. Selling does not change it.

#### Scenario: Two purchases

- GIVEN 10 shares bought at 100,00 € with an order cost of 5,00 €, then 10 at 120,00 € without
- THEN 20 shares are held at an average cost of 110,25 €

### Requirement: Selling

For each sale the system SHALL compute and keep the realized gain: price minus average cost, times the quantity, minus the order cost. More shares than are held MUST NOT be sold.

#### Scenario: A gain

- GIVEN 20 shares held at an average cost of 110,25 €
- WHEN 5 are sold at 130,00 € with an order cost of 2,00 €
- THEN the realized gain is 96,75 €

#### Scenario: Too many

- GIVEN 20 shares held
- WHEN 21 are sold
- THEN it is refused

### Requirement: Tax reserve

For each sale with a gain, the system SHALL compute and keep the tax to set aside, at the PFU rate of that moment (30 % unless configured). For a loss it is zero.

#### Scenario: The rate changes later

- GIVEN a sale recorded with a rate of 30 %
- WHEN the rate is changed to 31 %
- THEN the reserve of that sale does not change

### Requirement: Prices

Prices SHALL be entered by hand, at most one per instrument and day. The latest one gives the unrealized gain of a position: price minus average cost, times the quantity.

#### Scenario: Corrected on the same day

- GIVEN a price entered today
- WHEN another one is entered today
- THEN it replaces the first

### Requirement: Equity in dollars

For each vesting or sale of equity in dollars, the system SHALL keep the gross and net amounts and that event's exchange rate, and compute the tax withheld (gross minus net) and the net amount in euros.

#### Scenario: A vesting

- GIVEN 1 000,00 $ gross, 600,00 $ net and a rate of 0,90 € per dollar
- THEN 400,00 $ were withheld and the net amount is 540,00 €
