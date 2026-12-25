# Delta for Web Client

## ADDED Requirements

### Requirement: Active and finished rules

The recurring rules SHALL be divided into two tabs: active, shown first, and finished. The one open SHALL stay open when a rule is changed. Each one SHALL be filtered by the categories of its own rules, and say so when it has none.

#### Scenario: Editing a finished rule

- GIVEN the tab of finished rules is open
- WHEN the category of one of them is changed
- THEN the same tab is still open

#### Scenario: Filtering the active rules

- GIVEN the active rules are limited to a category
- WHEN the tab of finished rules is opened
- THEN all the finished rules are shown

## REMOVED Requirements

### Requirement: Finished rules on request

**Reason**: they have a tab of their own.
**Migration**: none.
