# Delta for Web Client

## ADDED Requirements

### Requirement: Entries created by an agent

An entry created by an agent SHALL show it, with the name of the agent, among the entries and in the statement of its accounts.

#### Scenario: Recorded by Claude Code

- GIVEN an entry created by the agent "Claude Code", and another one typed in the page
- THEN only the first one has a mark, that tells "Claude Code"

## MODIFIED Requirements

### Requirement: Finding entries

The entries SHALL be limited, while typing, to those with a text in their description, category, tags or notes, and to a category and an account chosen from lists, together with the dates. These choices SHALL stay after an entry is added, changed or removed, and when other dates are chosen. Adding an entry that they leave out SHALL be notified as such.

#### Scenario: Spent on groceries last month

- GIVEN "Last month" is chosen
- WHEN the category "Groceries" is chosen
- THEN only the groceries of last month are shown

#### Scenario: An entry of another month

- GIVEN the current month is shown
- WHEN an entry of the month before is added
- THEN the notification says that it was saved, but is not among those shown
