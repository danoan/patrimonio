# Delta for Read payslips

## ADDED Requirements

### Requirement: Payslips

The API SHALL list the payslips, remove one, and take one in PDF, of up to 10 MB. It answers with the values read, or with the reason why the payslip is refused, and then nothing is saved.

#### Scenario: Not a payslip

- WHEN a PDF without any of the values is sent
- THEN the answer says which ones are missing and nothing changes
