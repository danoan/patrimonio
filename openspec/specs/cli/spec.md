# CLI Specification

## Purpose

The `patrimonio` command: everyday operations and database maintenance from a terminal. It is in English only.

## Requirements

### Requirement: Everyday operations

The CLI SHALL list, add and show the statement of accounts; list, search, add and delete transactions; list, post and skip recurring rules; and show the net worth, the projection and the split of costs.

#### Scenario: Recording an expense

- WHEN `patrimonio transactions add 19,99 --from CC --comment Lunch` runs
- THEN a transaction of 19,99 € leaves the account `CC`

### Requirement: Readable errors

For errors a user can cause, the CLI SHALL print a short message instead of a traceback, exit with a non-zero status and change nothing.

#### Scenario: An unknown account

- WHEN a transaction is added from an account code that does not exist
- THEN a message says so and nothing is recorded

### Requirement: Confirmation before deleting

Deleting a transaction SHALL show it and ask for confirmation, unless told not to.

#### Scenario: The answer is no

- WHEN the user answers no
- THEN the transaction is kept

### Requirement: Database maintenance

The CLI SHALL create and upgrade the schema of the configured database, and import the data of the first version.

#### Scenario: Starting from nothing

- GIVEN no `DATABASE_URL`
- WHEN `patrimonio db upgrade` runs
- THEN an empty `patrimonio.db` is ready to use
