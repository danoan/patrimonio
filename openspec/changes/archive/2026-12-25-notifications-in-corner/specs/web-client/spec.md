# Delta for Web Client

## ADDED Requirements

### Requirement: Notifications

A message that needs no answer from the user SHALL be shown in a panel at the bottom right of the page, which disappears by itself. A new message replaces the one shown.

#### Scenario: Something was saved

- WHEN the amount of a transaction is changed
- THEN "Saved" appears in the panel, and disappears after a few seconds

#### Scenario: Something was removed

- WHEN a transaction is removed
- THEN "Removed" appears in the panel

#### Scenario: An error, then a success

- GIVEN the panel shows that a value is invalid
- WHEN the value is corrected and saved
- THEN the panel shows "Saved" instead

### Requirement: Messages that need the user

A question, or an error next to an input that is still open, SHALL stay where it is until the user deals with it, and MUST NOT be shown as saved.

#### Scenario: A bad amount in a cell

- WHEN `abc` is saved in an amount cell
- THEN the error stays in the cell, and "Saved" does not appear
