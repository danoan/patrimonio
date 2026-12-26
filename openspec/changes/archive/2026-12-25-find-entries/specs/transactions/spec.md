# Delta for Transactions

## ADDED Requirements

### Requirement: Categories in use

The system SHALL list the distinct categories of transactions and recurring rules.

#### Scenario: Only in a rule

- GIVEN a rule with the category "Housing", not posted yet
- THEN "Housing" is in the list

## MODIFIED Requirements

### Requirement: Listing transactions

The system SHALL list transactions newest first, in pages, optionally limited to those between two dates (inclusive), with a text in their comment, category or tags in any case, of a category, and of an account on either side. All the limits given apply together. Pending ones are listed apart, not in the pages.

#### Scenario: A page past the end

- GIVEN two pages of transactions
- WHEN page 9 is asked for
- THEN the second page is returned

#### Scenario: Groceries of an account

- GIVEN groceries paid from accounts A and B
- WHEN the category "Groceries" and account A are asked for
- THEN only the groceries paid from A are listed
