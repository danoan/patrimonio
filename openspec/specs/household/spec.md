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
