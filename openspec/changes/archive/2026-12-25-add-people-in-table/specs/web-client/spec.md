# Delta for Web Client

## ADDED Requirements

### Requirement: Adding people in the table

People SHALL be added in the last row of their table, with one input under each column that can be filled in.

#### Scenario: A new person

- GIVEN the last row was clicked, anywhere along it, and every input was filled in
- WHEN Enter is pressed
- THEN the person is in the table, and the last row has the button again

#### Scenario: Changing one's mind

- GIVEN some inputs were filled in
- WHEN Escape is pressed
- THEN nobody is added, and the inputs are empty the next time

#### Scenario: An amount that cannot be read

- WHEN the row is saved with `abc` as an amount
- THEN a message is shown, nobody is added, and the row keeps what was typed

### Requirement: Explained columns of people

Every column of the table of people, other than the name, SHALL have a tooltip that says what the amount is and what it is used for.

#### Scenario: Why the net salary cannot be edited

- WHEN the pointer is over the "Net Salary" column header
- THEN a tooltip says that it is calculated, as net before PAS minus PAS
