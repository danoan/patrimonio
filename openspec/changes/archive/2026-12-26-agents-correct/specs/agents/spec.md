# Delta for Agents correct entries and rules

## ADDED Requirements

### Requirement: Correcting entries

An agent SHALL be able to change the date, amount, accounts, description, category and tags of an entry, and whether it is to be resolved, under the same rules as in the web client. Only what is given changes. The answer has the entry before and after.

#### Scenario: Only the amount

- WHEN an agent changes the amount of an entry from 100,00 € to 12,50 €
- THEN its other values stay the same, and the answer has both amounts

#### Scenario: Leaving it without a category

- WHEN an agent asks to clear the category of an entry
- THEN the entry has none

#### Scenario: Posted from a rule

- GIVEN an entry posted from a rule
- WHEN an agent changes its amount
- THEN the rule stays the same, and the answer says so

### Requirement: Correcting rules

An agent SHALL be able to change the description, amount, day, accounts, category, tags and note of a recurring rule. Entries already posted stay the same. A rule MUST keep at least one account. The answer has the rule before and after.

#### Scenario: The rent goes up

- GIVEN a rule for the rent of 800,00 €, posted this month
- WHEN an agent changes its amount to 850,00 €
- THEN the entry of this month is still of 800,00 €, and the next one is of 850,00 €

### Requirement: Adding notes

An agent SHALL be able to add a note to an entry. The same note twice in an entry MUST be refused.

#### Scenario: A second note

- GIVEN an entry with a note
- WHEN an agent adds another one
- THEN the entry has both

## MODIFIED Requirements

### Requirement: Tools that change data

The tools that change data SHALL be declared as such to the agent, and the others as only reading. Those that change what already exists SHALL be declared as destructive. No tool SHALL delete anything.

#### Scenario: Listing the tools

- WHEN an agent lists the tools
- THEN only `create_entry`, `post_recurring_rules`, `record_eur_trade`, `record_usd_event`, `upload_payslip`,
  `add_note`, `update_entry` and `update_recurring_rule` are declared as changing data
- AND only the last two are declared as destructive
