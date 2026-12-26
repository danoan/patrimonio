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

### Requirement: Income of each month in the split

The split SHALL use the income in the payslip of each person for the month. Without one it is an estimate: the closest payslip, the earlier of two equally close or, without any payslip, the amounts of the person. For dates in several months, the incomes of all of them are added, whole.

#### Scenario: Before a raise

- GIVEN payslips of 2 000,00 € net in November and 2 500,00 € net in December
- WHEN the split of November is opened in December
- THEN the income is 2 000,00 €

#### Scenario: A month without a payslip

- GIVEN a payslip of March, and none of April
- THEN the split of April uses the one of March, and says that it is an estimate

#### Scenario: Two months

- GIVEN those payslips of November and December
- WHEN the split is asked for from 1 November to 31 December
- THEN the income is 4 500,00 €

### Requirement: Personal money by month

The system SHALL give the split of each of the last 12 complete months, beginning with the first one that has fixed costs. It is computed from the entries and payslips, never stored.

#### Scenario: An entry is corrected

- GIVEN the personal money of last month
- WHEN the amount of a fixed cost of that month is corrected
- THEN the personal money of that month changes with it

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

A payslip SHALL NOT be saved as it was read, saying which value is the reason, if one of them is not found, may be more than one, or contradicts the others. The base of the PAS times its rate has to be the amount withheld, and both net amounts have to be between half of the gross and the gross. The user can give the values that are not certain, and an agent only the month and the person.

#### Scenario: A misread digit

- GIVEN a payslip with a base of 3 200,00 € for the PAS and a rate of 10 %, whose amount is read as 820,00 €
- THEN it is refused because of the net taxable income and the PAS rate

#### Scenario: From the 26th to the 25th

- GIVEN a payslip for the period from 26/11/2026 to 25/12/2026
- THEN it is refused until its month is given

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

### Requirement: Person of a payslip

The system SHALL find whose a payslip is by the names of the people of the household, of which all the words have to be in it, in any case and with or without accents. If someone is called Monsieur or Madame in it, only those names count. If the user or an agent says who it is, that comes first. If nobody or more than one person is found, it SHALL be asked for.

#### Scenario: Only the first name

- GIVEN a person called "Bruno" in the settings
- WHEN a payslip of "Monsieur Bruno SILVA COSTA" is uploaded
- THEN it is of Bruno

#### Scenario: Somebody else

- GIVEN a household of Alice and Bruno
- WHEN a payslip of "Monsieur Paul SILVA", who lives in "rue Bruno Costa", is uploaded
- THEN nothing is saved until they say who it is
