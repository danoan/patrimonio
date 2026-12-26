# Delta for Web Client

## ADDED Requirements

### Requirement: Expenses by category in the overview

The overview SHALL show the expenses of a month for each category, from the largest to the smallest, with a bar, the amount and the share of the total, and their total. Expenses are the entries with the expenses tag, as in the Split page. The current month is shown first, and the previous and next ones can be chosen without reloading the page. Currencies are never added to each other.

#### Scenario: A month with expenses

- GIVEN 300,00 € of "Home" and 100,00 € of "Food" with the expenses tag this month, and 50,00 € of "Food" without it
- WHEN the overview is opened
- THEN "Home" comes first with 300,00 € and 75 %, then "Food" with 100,00 € and 25 %, and the total is 400,00 €

#### Scenario: Another month

- WHEN the previous month is chosen
- THEN its expenses are shown, and the rest of the page does not change

#### Scenario: The entries of a category

- WHEN "Food" is clicked
- THEN the Transactions page opens with the entries of "Food" in that month

#### Scenario: Rules not posted yet

- GIVEN a rule with the expenses tag that is pending in the month shown
- THEN a note says that the total does not include it

#### Scenario: No tag for expenses

- GIVEN no expenses tag in the settings
- THEN the overview says so, with a link to choose it

### Requirement: Values in the charts of the overview

The charts of the monthly evolution and of the projection SHALL tell the month and the amount of the point closest to the mouse, or to the finger. With the keyboard, the arrows go from one point to the next.

#### Scenario: With the mouse

- WHEN the mouse is over a month of a chart
- THEN that point is marked, with its month and amount next to it, until the mouse leaves the chart

#### Scenario: With the keyboard

- GIVEN the focus is in a chart
- WHEN the left arrow is pressed twice
- THEN the month and the amount before the last ones are shown

## MODIFIED Requirements

### Requirement: Projection in the overview

The overview SHALL end with the projection of the next 24 months, or of 12 or 36 if the user chooses so: the total of each tier in the last month, and a chart of the total of each month.

#### Scenario: Another number of months

- WHEN 12 months are chosen
- THEN the projection shows 12 months, and the rest of the page does not change

#### Scenario: The former address

- WHEN `/projection` is opened
- THEN the overview opens at the projection
