# Delta for Web Client

## MODIFIED Requirements

### Requirement: Split by month

The period of the split SHALL be chosen in the same way as that of the entries: last month, current month, next month or custom dates, of which both are needed. The current month SHALL be used when the page is opened, so there is always a choice in use.

#### Scenario: Last month

- GIVEN it is March 2026
- WHEN "Last month" is chosen
- THEN the fixed costs are those from 2026-02-01 to 2026-02-28

#### Scenario: Next month

- GIVEN it is March 2026, and the rules of April are posted
- WHEN "Next month" is chosen
- THEN the fixed costs are those from 2026-04-01 to 2026-04-30
