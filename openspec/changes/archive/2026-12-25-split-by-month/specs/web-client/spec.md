# Delta for Web Client

## ADDED Requirements

### Requirement: Split by month

The period of the split SHALL be chosen in the same way as that of the entries: last month, current month or custom dates, of which both are needed. The current month SHALL be used when the page is opened, so there is always a choice in use.

#### Scenario: Last month

- GIVEN it is March 2026
- WHEN "Last month" is chosen
- THEN the fixed costs are those from 2026-02-01 to 2026-02-28
