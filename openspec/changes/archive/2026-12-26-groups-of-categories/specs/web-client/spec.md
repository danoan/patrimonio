# Delta for Web Client

## ADDED Requirements

### Requirement: Expenses by group in the overview

The overview SHALL show the expenses of the month chosen for the expenses by category in a pie chart with the three groups of categories, each with its name, amount and share. Entries without a category are in the group of expenses. Leisure includes the personal money of each person in that month, as in the Split page, and tells how much it is.

#### Scenario: A month with the three groups

- GIVEN expenses of 100,00 € in savings, 300,00 € in expenses and 100,00 € in leisure
- AND nobody in the household has an income
- THEN the pie shows them with 20 %, 60 % and 20 %

#### Scenario: Personal money

- GIVEN incomes of 1 000,00 €, and expenses of 600,00 € in the group of expenses
- THEN leisure has 400,00 €, or 40 %, and says that they are personal
- AND the bars and their total have only the 600,00 €

#### Scenario: Expenses above the income

- GIVEN incomes of 500,00 €, and expenses of 600,00 €
- THEN there is no personal money in leisure

#### Scenario: Another month

- WHEN the previous month is chosen
- THEN the pie and the bars both show it

### Requirement: Choosing the group of a category

The settings SHALL have a tab with all the categories in use, each with its group, which can be changed.

#### Scenario: Moving a category

- WHEN leisure is chosen for "Travel"
- THEN it is saved, and the pie chart counts "Travel" in leisure
