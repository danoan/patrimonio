# History Specification

## Purpose

What was changed in the household's data, by whom, and how to undo it.

Not in the history: what does not go through the application, such as the import from the first
version, the example database and schema upgrades; and what nobody decided, such as when an agent was
last used.

Known gap, not intended behavior: undoing something of a past month does not correct the chart of the
net worth, whose past months are computed once (see `net-worth`).

## Requirements

### Requirement: Every change is recorded

The system SHALL record every change to the household's data with its date and time, who made it (the web client, the CLI, or an agent by its name and client id), what it did, and the values before and after. What is done by one request or command is one change. A refused operation leaves no record, nor does one that changes nothing. Records are kept forever.

#### Scenario: Correcting an amount

- WHEN the amount of an entry is corrected from 50,00 € to 55,00 €
- THEN the history has a change by the web client, with both amounts

#### Scenario: Several rules at once

- WHEN eight pending rules are posted together
- THEN the history has one change, with the eight entries

#### Scenario: An agent revoked since

- GIVEN a change made by the agent "Claude Code"
- WHEN that agent is revoked
- THEN the change still says "Claude Code"

### Requirement: Undoing a change

A change SHALL be undoable: what it created is deleted, what it deleted returns, and what it changed gets its earlier values, all or nothing. Undoing is recorded as a change, and can be undone. A change MUST NOT be undone twice in a row.

#### Scenario: A deleted entry

- GIVEN an entry with two notes, which was deleted
- WHEN that change is undone
- THEN the entry is back with its notes, and the balances are as before

#### Scenario: Rules posted by mistake

- GIVEN eight rules posted together
- WHEN that change is undone
- THEN the eight entries are gone, and the rules are pending again

#### Scenario: Undoing by mistake

- GIVEN a change that was undone
- WHEN the undoing is undone
- THEN the data is as it was after the change

### Requirement: Later changes are safe

A change MUST NOT be undone while a later one depends on it. The refusal SHALL name the later change or, if there is none, say what is in the way.

#### Scenario: Corrected twice

- GIVEN an amount corrected from 50,00 € to 55,00 €, and then to 60,00 €
- WHEN the first correction is undone
- THEN it is refused, and the message names the second one

#### Scenario: An account in use

- GIVEN an account that was added, and then an entry recorded in it
- WHEN adding the account is undone
- THEN it is refused, and the message names the entry

#### Scenario: Shares sold since

- GIVEN a purchase of shares, and then a sale of the same stock
- WHEN the purchase is undone
- THEN it is refused, as the gain of the sale depends on it

### Requirement: Agents in the history

Adding and revoking an agent SHALL be recorded, without its token, and MUST NOT be undoable.

#### Scenario: A revoked agent

- GIVEN an agent that was revoked
- THEN the history says so, and offers no way to undo it
