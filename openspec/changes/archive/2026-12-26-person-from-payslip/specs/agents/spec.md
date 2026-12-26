# Delta for Person from the payslip

## MODIFIED Requirements

### Requirement: Uploading a payslip as an agent

An agent SHALL be able to upload a payslip by the path of a PDF in the computer where the MCP server runs, saying whose it is or its month only if the payslip does not. The answer SHALL have the person and the month, and MUST NOT have any amount or rate. If there is already a payslip for that month, it MUST be refused.

#### Scenario: A new payslip

- WHEN an agent uploads `/home/alice/december.pdf`, which is of Alice
- THEN her salary is updated, and the agent only gets her name and the month

#### Scenario: Already there

- GIVEN Alice has a payslip for December
- WHEN an agent uploads another one for that month
- THEN it is refused, and nothing changes
