# Delta for Web Client

## ADDED Requirements

### Requirement: Valuation section

The page of an account SHALL show its monthly valuations, and the form to record them, only if the account is of type `variable`.

#### Scenario: A savings account

- WHEN the page of an account of type `savings` is opened
- THEN it has no valuation section

#### Scenario: A variable account without valuations

- WHEN the page of an account of type `variable` without valuations is opened
- THEN the form to record the first one is shown
