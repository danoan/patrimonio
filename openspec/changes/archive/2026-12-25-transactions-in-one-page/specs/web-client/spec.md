# Delta for Web Client

## ADDED Requirements

### Requirement: Transactions in one page

The Transactions page SHALL have a tab for the entries, shown first, and one for the recurring rules, each with its own address. While rules are pending for the current month, a notice above the tabs SHALL say how many and offer to apply them.

#### Scenario: Applying the rules from the entries

- GIVEN the tab of entries is open, and a rule is pending
- WHEN the rules are applied from the notice
- THEN the new entry is in the table, without reloading the page, and the notice is gone

#### Scenario: The former address

- WHEN `/recurring` is opened
- THEN the Transactions page opens on the tab of recurring rules

### Requirement: Adding entries in the table

Entries SHALL be added in the first row of their table, which is otherwise used in the same way as the last row of the table of people. The dates chosen in the filter SHALL still apply afterwards.

#### Scenario: A new entry

- GIVEN the first row was clicked, and a date, an account and an amount were filled in
- WHEN Enter is pressed
- THEN the entry is in the table, and the first row has the button again

### Requirement: Grouping rules by account

The tab of recurring rules SHALL show them in a list, or grouped by account with the total of each one. The choice SHALL stay the same when a rule is added or changed.

#### Scenario: Adding a rule while grouped

- GIVEN the rules are grouped by account
- WHEN a rule is added
- THEN they are still grouped, and the total of its account includes it
