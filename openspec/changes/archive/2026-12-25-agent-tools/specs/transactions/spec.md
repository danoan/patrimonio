# Delta for Transactions

## ADDED Requirements

### Requirement: Who created an entry

An entry created by an agent SHALL keep the name and the client id of that agent, also after it is revoked. The agent MUST NOT be able to choose them.

#### Scenario: The agent was revoked

- GIVEN an entry created by the agent "Claude Code"
- WHEN that agent is revoked
- THEN the entry still says that "Claude Code" created it

## MODIFIED Requirements

### Requirement: Listing transactions

The system SHALL list transactions newest first, in pages, optionally limited to those between two dates (inclusive), with a text in their comment, category, tags or notes in any case, of a category, with a tag, and of an account on either side. All the limits given apply together. Pending ones are listed apart, not in the pages, unless they are asked for.

#### Scenario: A page past the end

- GIVEN two pages of transactions
- WHEN page 9 is asked for
- THEN the second page is returned

#### Scenario: Groceries of an account

- GIVEN groceries paid from accounts A and B
- WHEN the category "Groceries" and account A are asked for
- THEN only the groceries paid from A are listed
