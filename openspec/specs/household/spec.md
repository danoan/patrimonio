# Household Specification

## Purpose

The people of the household: what each one earns, what each one contributes to common costs, and an
estimate of their income tax.

PAS (*prélèvement à la source*) is the French income tax withheld from salaries.

## Requirements

### Requirement: Net income of a person

The net income of a person SHALL be their monthly pay before PAS, minus the PAS withheld: their net taxable income times their withholding rate.

#### Scenario: PAS uses the taxable income

- GIVEN 3 000,00 € of pay before PAS, 3 200,00 € of net taxable income and a rate of 10 %
- THEN 320,00 € are withheld and the net income is 2 680,00 €

### Requirement: Fair split of fixed costs

Each person SHALL contribute the same percentage of their net income to the fixed costs of a period. The rest is their personal money.

#### Scenario: Different incomes

- GIVEN net incomes of 2 680,00 € and 2 000,00 €, and fixed costs of 936,00 €
- THEN each contributes 20 %: 536,00 € and 400,00 €
- AND 2 144,00 € and 1 600,00 € are left to them

### Requirement: What counts as fixed costs

Fixed costs SHALL be the transactions dated in the period that carry the tag chosen in the settings. The tag does not have to be in use yet. Without a chosen tag they are zero.

#### Scenario: Rent is tagged

- GIVEN the chosen tag is `fixed`, and a rule for the rent carries it
- WHEN the rent is posted
- THEN it counts as a fixed cost of its month

#### Scenario: A tag not used yet

- GIVEN the chosen tag is `viagem`, and no transaction carries it
- THEN fixed costs are zero

### Requirement: Period of the split

The split SHALL cover a range of dates, inclusive, the current month by default.

#### Scenario: Dates in the wrong order

- WHEN the start is after the end
- THEN the two are swapped

### Requirement: Income tax estimate

The system SHALL estimate each person's annual income tax by applying the tax brackets to twelve times their average monthly net taxable income, and show how a twelfth of it differs from the PAS withheld. It is an estimate for a single person, without the family quotient.

#### Scenario: Three brackets

- GIVEN the default brackets and an average net taxable income of 2 500,00 € per month
- THEN the estimate is 2 286,23 € per year, or 190,51 € per month

### Requirement: Tax brackets

The tax brackets SHALL be editable, and start as the French ones of 2024.

#### Scenario: Back to the defaults

- GIVEN edited brackets
- WHEN they are reset
- THEN the brackets of 2024 are used again

### Requirement: Values of a payslip

The system SHALL find in a French payslip in PDF, with text or scanned, its month, the gross, the net before PAS, the net taxable income and the PAS rate. It MUST NOT send the payslip to any other service, nor keep the file.

#### Scenario: Next to the totals of the year

- GIVEN a payslip with 3 900,00 € of gross, and 46 800,00 € since January in a column named "Cumul"
- THEN the gross is 3 900,00 €

#### Scenario: The line of the PAS

- GIVEN a payslip whose PAS has a base of 3 200,00 €, a rate of 10 % and an amount of 320,00 €
- THEN the net taxable income is 3 200,00 € and the PAS rate is 10 %

#### Scenario: A scanned payslip

- GIVEN a PDF that only has the image of a payslip
- THEN its values are found too

### Requirement: Uncertain payslips are refused

A payslip SHALL be refused, saying which value is the reason, if one of them is not found, may be more than one, or contradicts the others. The base of the PAS times its rate has to be the amount withheld, and both net amounts have to be between half of the gross and the gross. If only the month is not clear, the user SHALL be able to say it.

#### Scenario: A misread digit

- GIVEN a payslip with a base of 3 200,00 € for the PAS and a rate of 10 %, whose amount is read as 820,00 €
- THEN it is refused because of the net taxable income and the PAS rate

#### Scenario: From the 26th to the 25th

- GIVEN a payslip for the period from 26/11/2026 to 25/12/2026
- THEN it is refused until the user says its month

### Requirement: Salary from the payslips

The gross, the net before PAS, the net taxable income and the PAS rate of a person SHALL be those of their latest payslip, when one is added or removed. There is one payslip per person and month: another one replaces it. If none is left, the values stay as they are.

#### Scenario: An older payslip

- GIVEN Alice has a payslip for December
- WHEN the one for October is added
- THEN her salary is still the one of December

### Requirement: Average from the payslips

The average net taxable income of a person who has payslips SHALL be the one of those in the 12 months that end with the latest. It MUST NOT be edited then.

#### Scenario: Three payslips

- GIVEN payslips with 3 000,00 €, 3 100,00 € and 3 200,00 € of net taxable income in the last 12 months, and an older one
- THEN the average is 3 100,00 €
