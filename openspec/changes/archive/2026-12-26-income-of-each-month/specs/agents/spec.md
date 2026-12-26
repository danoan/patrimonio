# Delta for Agents

## MODIFIED Requirements

### Requirement: Contributions

An agent SHALL be able to get the split of the expenses of one month, the current one by default: for each person the net income, whether it is an estimate, the contribution, and what is left as personal money. It SHALL say which rules with the expenses tag are still pending in that month.

#### Scenario: The rent was not posted yet

- GIVEN the rule for the rent has the expenses tag and is pending this month
- WHEN the split is asked for
- THEN the answer names the rent as missing from the expenses

#### Scenario: A month without a payslip

- GIVEN a person without a payslip of the month asked for
- THEN the answer says that their income is an estimate
