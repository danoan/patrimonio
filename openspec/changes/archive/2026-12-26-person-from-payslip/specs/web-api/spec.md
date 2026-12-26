# Delta for Person from the payslip

## ADDED Requirements

### Requirement: Reading and saving a payslip apart

The API SHALL be able to read a payslip in PDF without saving anything, answering with every value that is certain even if others are not, and to save the payslip of a person and month with the values given.

#### Scenario: One value is missing

- WHEN a payslip without the net before PAS is read
- THEN the answer has the other values and says which one is missing, and nothing is saved
