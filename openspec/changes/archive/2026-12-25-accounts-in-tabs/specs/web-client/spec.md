# Delta for Web Client

## ADDED Requirements

### Requirement: Accounts in tabs

The Accounts page SHALL have one tab for each account type, each with its own address, with checking accounts shown first. The opening date and balance SHALL be shown, and be editable like the other details.

#### Scenario: Changing the type

- GIVEN a checking account
- WHEN its type is changed to savings
- THEN it is in the tab of savings, and the tab of checking accounts stays open

#### Scenario: Correcting the opening balance

- GIVEN an account without transactions, opened with 100,00 €
- WHEN its opening balance is changed to 150,00 € in the table
- THEN its balance is 150,00 €

### Requirement: Adding accounts in the table

Accounts SHALL be added in the last row of the table of a tab, in the same way as people, and get the type of that tab. The balance is calculated, so it has no input.

#### Scenario: A new savings account

- GIVEN the tab of savings is open
- WHEN an account is added in the last row
- THEN it is a savings account, and the same tab stays open

#### Scenario: A code already used

- WHEN the row is saved with the code of another account
- THEN a message is shown, no account is added, and the row keeps what was typed
