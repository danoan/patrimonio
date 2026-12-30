# Delta for Agents create rules

## ADDED Requirements

### Requirement: Creating rules

An agent SHALL be able to create a recurring rule, fixed or in installments, with a description, an amount, a day, a first month, and optionally a category, tags and a note. Installments come with their number, and a fixed rule may have a last month. No entry is created until the rule is posted.

#### Scenario: Paying back the savings

- WHEN an agent creates a rule of 20 installments of 20,00 € to the savings account, from `2027-02` on
- THEN its last month is `2028-09`, and the answer has 20 installments and 400,00 € left

### Requirement: Rules that agents cannot create

A rule created by an agent MUST have at least one account, and a first month that is not before the current one. If there is already an active rule with the same type, description, amount, accounts and first month, it MUST be refused unless the agent states that it is another one.

#### Scenario: The answer to a new rule was lost

- GIVEN a rule that an agent created, without getting the answer
- WHEN it tries to create the same one again
- THEN it is refused, and the message tells which rule is already there

#### Scenario: From a past month

- WHEN an agent creates a rule whose first month is before the current one
- THEN it is refused, and no entry is created

## MODIFIED Requirements

### Requirement: Tools that change data

The tools that change data SHALL be declared as such to the agent, and the others as only reading. Those that change what already exists SHALL be declared as destructive. No tool SHALL delete anything.

#### Scenario: Listing the tools

- WHEN an agent lists the tools
- THEN only `create_entry`, `create_recurring_rule`, `post_recurring_rules`, `record_eur_trade`, `record_usd_event`,
  `upload_payslip`, `add_note`, `update_entry` and `update_recurring_rule` are declared as changing data
- AND only the last two are declared as destructive
