# Delta for Web Client

## ADDED Requirements

### Requirement: Finding entries

The entries SHALL be limited, while typing, to those with a text in their description, category or tags, and to a category and an account chosen from lists, together with the dates. These choices SHALL stay after an entry is added, changed or removed, and when other dates are chosen. Adding an entry that they leave out SHALL be notified as such.

#### Scenario: Spent on groceries last month

- GIVEN "Last month" is chosen
- WHEN the category "Groceries" is chosen
- THEN only the groceries of last month are shown

#### Scenario: An entry of another month

- GIVEN the current month is shown
- WHEN an entry of the month before is added
- THEN the notification says that it was saved, but is not among those shown

### Requirement: Direction of the money

The amount of an entry SHALL have a plus sign if it comes from outside, a minus sign if it goes outside, each with its color, and neither if it moves between two accounts.

#### Scenario: A salary and a transfer

- GIVEN a salary, and a transfer to the savings account
- THEN the salary has a plus sign, and the transfer has no sign

### Requirement: Suggested categories and tags

The fields for a category or for tags in the pages of transactions and of an account SHALL offer the ones in use while typing. New ones can still be typed.

#### Scenario: A second tag

- GIVEN "home, " was typed as tags
- THEN each other tag is offered after "home"

## MODIFIED Requirements

### Requirement: Entries by month

The entries SHALL be limited with one click to those of last month or of the current month, whole months in both cases, or to custom dates typed in a dialog, of which either can be left empty. The choice in use SHALL be highlighted. The current month SHALL be used when the page is opened, and one more click SHALL show the entries of all dates. Entries to resolve are always all shown.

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
