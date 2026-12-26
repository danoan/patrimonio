# Delta for Web Client

## ADDED Requirements

### Requirement: Adding US stock events in the table

Vestings and sales in dollars SHALL be added in the last row of their table, in the same way as people. The withholding and the net amount in euros are calculated, so they have no input.

#### Scenario: A new sale

- GIVEN the last row was clicked, and a sale of 1 000,00 US$ gross and 600,00 US$ net was typed, at a rate of `0.92`
- WHEN Enter is pressed
- THEN the sale is in the table, with 400,00 US$ withheld and 552,00 € net, and the totals above include it

#### Scenario: Which rate to type

- WHEN the pointer is over the input of the rate
- THEN a tooltip says that it is in euros per dollar
