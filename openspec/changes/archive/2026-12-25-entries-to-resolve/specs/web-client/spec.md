# Delta for Web Client

## ADDED Requirements

### Requirement: Entries to resolve

Entries tracked and not yet resolved SHALL be listed in a table of their own, named "To resolve", above the others. It SHALL be shown only while there are any.

#### Scenario: The last one is resolved

- GIVEN a single entry to resolve
- WHEN it is resolved
- THEN it is among the other entries, and the table "To resolve" is gone

### Requirement: Only tables with rules

The tab of recurring rules SHALL leave out the tables that would be empty: active or finished, fixed or in installments. Without any active rule, it SHALL say so.

#### Scenario: Only fixed rules

- GIVEN one active fixed rule, and no other
- THEN a single table is shown
