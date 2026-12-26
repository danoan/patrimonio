# Delta for Read payslips

## ADDED Requirements

### Requirement: Table of payslips

The tab of the household SHALL have, below the table of people, one with the payslips, the newest month first: their month, person, amounts, PAS rate and when they were uploaded. One is uploaded in the last row, in the same way as people, and removed with a button that asks for confirmation. Both update the table of people at once. If a payslip is refused, nothing SHALL change and a message SHALL say why.

#### Scenario: A new payslip

- WHEN the payslip of December is uploaded for Alice
- THEN it is in the table, and the table of people has its amounts and its PAS rate for Alice
- AND it is one change in the history, which can be undone

#### Scenario: The average

- GIVEN Alice has three payslips in the last 12 months
- THEN her average net taxable income says that it is of 3 out of 12, and cannot be edited

#### Scenario: Something else

- WHEN a file that is not a PDF is uploaded
- THEN a message says so and nothing changes
