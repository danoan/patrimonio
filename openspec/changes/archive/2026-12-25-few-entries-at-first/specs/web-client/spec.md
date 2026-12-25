# Delta for Web Client

## ADDED Requirements

### Requirement: Few entries at first

The tables of entries and of entries to resolve SHALL show 5 rows, the latest entries first. If there are more, the last row SHALL say how many, and show up to 20 when clicked, then 20 more each time. When all are shown, it SHALL go back to 5. As many SHALL be shown after one is changed or removed, and 5 again when other dates are chosen.

#### Scenario: Entries of a month

- GIVEN last month has 45 entries, of which 5 are shown
- WHEN the last row, "Show more (40)", is clicked
- THEN 20 are shown, all of last month, and the last row says that 25 are left

#### Scenario: Adding an older entry

- GIVEN 5 entries are shown, and 30 are more recent than the 14th
- WHEN an entry is added for the 14th
- THEN 40 are shown, the new one included
