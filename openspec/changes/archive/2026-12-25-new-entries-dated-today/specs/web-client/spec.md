# Delta for Web Client

## MODIFIED Requirements

### Requirement: Adding entries in the table

Entries SHALL be added in the first row of their table, which is otherwise used in the same way as the last row of the table of people. The date SHALL be the current day until another is chosen. The dates chosen in the filter SHALL still apply afterwards.

#### Scenario: A new entry

- GIVEN the first row was clicked, and a date, an account and an amount were filled in
- WHEN Enter is pressed
- THEN the entry is in the table, and the first row has the button again

#### Scenario: Without choosing a date

- GIVEN it is 2026-03-10, and only an account and an amount were filled in
- WHEN Enter is pressed
- THEN the entry is dated 2026-03-10
