# Delta for Agents

## MODIFIED Requirements

### Requirement: Totals of entries

An agent SHALL be able to get the totals of the entries between two dates, inclusive, optionally of a category, a tag or an account, and grouped by category, tag, month or account. For each currency they are: the expenses, which are the entries with the expenses tag; the other money that went out; and the other money that came in. Entries between two accounts count only if they have the tag. Entries to resolve are included.

#### Scenario: Expenses in a category

- GIVEN 100,00 € of "Travel" with the expenses tag, and 40,00 € of "Travel" without it, all paid in March
- WHEN the totals of "Travel" in March are asked for
- THEN expenses are 100,00 €, and the other money out is 40,00 €

#### Scenario: Same as the split

- WHEN the totals of a month are asked for
- THEN the expenses are equal to the costs in the Split page for that month

#### Scenario: Savings

- GIVEN a transfer of 200,00 € without the tag, to a savings account
- THEN it is in none of the totals

#### Scenario: Paying back the savings

- GIVEN 300,00 € taken from the savings account without the tag, and 100,00 € put back this month with it
- THEN the expenses of this month include the 100,00 €, and not the 300,00 €

#### Scenario: Rules not posted yet

- GIVEN rules pending in the dates asked for
- THEN the answer says how many, as the totals do not include them

#### Scenario: An expense without accounts

- GIVEN a rule of 18,00 € with the expenses tag and without accounts, posted this month
- THEN the expenses of this month in euros include the 18,00 €

#### Scenario: Neither accounts nor the tag

- GIVEN an entry without accounts nor the expenses tag
- THEN it is in none of the totals
