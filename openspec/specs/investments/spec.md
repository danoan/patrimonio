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

### Requirement: Tickers

A stock SHALL be identified by a unique ticker, in capital letters, and SHALL have one currency.

#### Scenario: The same ticker twice

- GIVEN the ticker `ABC`
- WHEN `abc` is created
- THEN it is refused

### Requirement: Totals of stocks in euros

The system SHALL compute, for the stocks in euros, the amount invested (average cost of the shares held), their current value, the unrealized gain (value minus invested) and the realized gain of every sale, including those of stocks no longer held. While a stock held has no price, the value and the unrealized gain SHALL be unknown.

#### Scenario: Shares held, and shares sold

- GIVEN 10 shares held with an average cost of 20,00 € and a price of 18,00 €, and another stock sold entirely with a gain of 15,00 €
- THEN 200,00 € are invested, worth 180,00 €, with an unrealized loss of 20,00 € and a realized gain of 15,00 €

#### Scenario: A price is missing

- GIVEN two stocks held, one of them without a price
- THEN the value and the unrealized gain are unknown, and the ticker without a price is named
