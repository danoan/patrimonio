# Delta for Web Client

## ADDED Requirements

### Requirement: Grouping entries by account

The entries SHALL be shown in a list, or grouped by account. Each group has the number of entries, the money that came in, the money that went out and the difference, and opens to show its entries. All the entries in the dates and filters chosen count, those to resolve included. The choice SHALL stay when other dates or filters are chosen, and when the page is reloaded. The list is where entries are added and changed.

#### Scenario: Last month by account

- GIVEN the entries are grouped by account
- WHEN "Last month" is chosen
- THEN they are still grouped, with the totals of last month

#### Scenario: More than what the list shows

- GIVEN an account with 30 entries of 1,00 € this month, of which the list shows 5
- WHEN they are grouped by account
- THEN the group says 30 entries and 30,00 €

#### Scenario: Only an account

- GIVEN a transfer from A to B
- WHEN the entries are grouped, and the account A is chosen
- THEN there is only the group of A

## MODIFIED Requirements

### Requirement: Entries by month

The entries SHALL be limited with one click to those of last month, of the current month or of next month, whole months in all cases, or to custom dates typed in a dialog, of which either can be left empty. The choice in use SHALL be highlighted. The current month SHALL be used when the page is opened, and one more click SHALL show the entries of all dates. Entries to resolve are always all shown.

#### Scenario: Last month

- GIVEN it is March 2026
- WHEN "Last month" is chosen
- THEN the entries from 2026-02-01 to 2026-02-28 are shown

#### Scenario: Rules posted ahead

- GIVEN it is March 2026, and the rules of April are posted
- WHEN "Next month" is chosen
- THEN their entries are shown

#### Scenario: Custom dates

- WHEN "Custom" is chosen, and only 2026-01-01 is entered, as the first date
- THEN the entries since then are shown, and the button shows the date

#### Scenario: Nothing in the dates

- GIVEN there are entries, but none this month
- WHEN "Current month" is chosen
- THEN the table says that there are no entries in these dates

## REMOVED Requirements

### Requirement: Grouping rules by account

**Reason**: The entries are grouped instead, which tells what happened in each account.
**Migration**: Group the entries of a month whose rules are posted.
