# Delta for Web Client

## ADDED Requirements

### Requirement: Entries by month

The entries SHALL be limited with one click to those of last month or of the current month, whole months in both cases, or to custom dates typed in a dialog, of which either can be left empty. The choice in use SHALL be highlighted and can be cleared. Every entry SHALL be shown while there is none. Entries to resolve are always all shown.

#### Scenario: Last month

- GIVEN it is March 2026
- WHEN "Last month" is chosen
- THEN the entries from 2026-02-01 to 2026-02-28 are shown

#### Scenario: Custom dates

- WHEN "Custom" is chosen, and only 2026-01-01 is entered, as the first date
- THEN the entries since then are shown, and the button shows the date

#### Scenario: Nothing in the dates

- GIVEN there are entries, but none this month
- WHEN "Current month" is chosen
- THEN the table says that there are no entries in these dates
