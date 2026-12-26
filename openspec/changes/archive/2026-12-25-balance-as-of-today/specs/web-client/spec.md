# Delta for Web Client

## ADDED Requirements

### Requirement: Later entries in the page of an account

The page of an account SHALL show its balance as of today and, only if there are entries dated later, the balance with them. In the statement, those entries SHALL look different from the others.

#### Scenario: Nothing ahead

- GIVEN an account whose entries are all dated up to today
- THEN a single balance is shown
