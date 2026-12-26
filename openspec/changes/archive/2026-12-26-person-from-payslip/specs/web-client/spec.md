# Delta for Person from the payslip

## ADDED Requirements

### Requirement: Checking a payslip

The button to upload a payslip SHALL open the window to choose the file. Once read, a dialog SHALL show its person, month, amounts and PAS rate, all of which can be changed. What is not clear in the payslip is empty, and has to be filled in. Nothing SHALL be saved until the user includes it. If there is already a payslip of that person and month, the dialog SHALL say that it will be replaced before doing so.

#### Scenario: Correcting a value

- GIVEN the dialog with a gross of 3 900,00 €
- WHEN the user changes it to 4 000,00 € and includes the payslip
- THEN it is saved with 4 000,00 €

#### Scenario: Cancelling

- WHEN the user closes the dialog without including the payslip
- THEN nothing changes

#### Scenario: Another payslip of the month

- GIVEN Alice has a payslip for December
- WHEN another one is included for that month
- THEN the user is told that it takes the place of the first, and it is saved only if they confirm

## MODIFIED Requirements

### Requirement: Table of payslips

The tab of the household SHALL have, below the table of people, one with the payslips, the newest month first: their month, person, amounts, PAS rate and when they were uploaded. One is added with the button in the last row, and removed with a button that asks for confirmation. Both update the table of people at once.

#### Scenario: A new payslip

- WHEN the payslip of Alice for December is included
- THEN it is in the table, and the table of people has its amounts and its PAS rate for Alice
- AND it is one change in the history, which can be undone

#### Scenario: The average

- GIVEN Alice has three payslips in the last 12 months
- THEN her average net taxable income says that it is of 3 out of 12, and cannot be edited

#### Scenario: Something else

- WHEN a file that is not a PDF is chosen
- THEN a message says so and nothing changes
