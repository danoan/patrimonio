# Delta for Web Client

## ADDED Requirements

### Requirement: Form of a recurring rule

A recurring rule SHALL be added in a dialog with three tabs: payment (type, description, amount and accounts), schedule (day, first month, and last month or number of installments) and details (category, tags and note). Each field SHALL have a description. The last month SHALL be asked for fixed rules only, and the number of installments, which is required, for installments only. The first month SHALL be the current one at first.

#### Scenario: Only the payment

- GIVEN the description and the amount of a fixed rule are filled in
- WHEN "Create rule" is clicked in the first tab
- THEN the rule is created, starting in the current month on the 1st

#### Scenario: A required field in another tab

- GIVEN the type is installments, and their number is empty
- WHEN "Create rule" is clicked in the first tab
- THEN no rule is created, and the schedule is open on that field

#### Scenario: Another rule

- GIVEN a rule was just created
- WHEN the dialog is opened again
- THEN its fields are as at first, in the first tab
