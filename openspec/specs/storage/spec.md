# Storage Specification

## Purpose

Where the data is kept, how its structure evolves, and how the data of the first version is brought in.

## Requirements

### Requirement: Choice of database

The system SHALL keep its data in SQLite or Postgres, as told by `DATABASE_URL`. Without it, a SQLite file named `patrimonio.db` in the working directory is used.

#### Scenario: Another kind of database

- WHEN `DATABASE_URL` starts with `mysql://`
- THEN it is refused, and the message names the supported kinds

### Requirement: Schema upgrades

`patrimonio db upgrade` SHALL create the schema or bring it up to date, keeping the data. Running it again changes nothing. Every migration MUST work, forwards and backwards, on both databases.

#### Scenario: The schema is missing

- GIVEN a new database
- WHEN a command needs data
- THEN it fails with a message that says to run `patrimonio db upgrade`

### Requirement: References are valid

The system MUST NOT store a reference to something that does not exist, and MUST NOT give a new entry the id of a deleted one.

#### Scenario: The last transaction is deleted

- GIVEN a page still showing the most recent transaction, which was deleted since
- WHEN another transaction is recorded
- THEN it gets a new id, and the old page cannot change it by mistake

### Requirement: Simultaneous use of SQLite

On SQLite, transactions SHALL wait for each other for up to 30 seconds, not fail at once or overwrite each other.

#### Scenario: Many at once

- WHEN 80 increments of the same value are made by 8 threads
- THEN the value has grown by 80

### Requirement: Files of the first version

The system MUST leave a database file of the first version unchanged, and refuse to work on it directly.

#### Scenario: DATABASE_URL points at an old file

- WHEN `patrimonio db upgrade` runs on it
- THEN it fails, and the message says how to import the data

### Requirement: Import from the first version

`patrimonio db import-sqlite` SHALL copy every row of an old file, keeping ids, into a database without data. It copies everything or nothing.

#### Scenario: A row is not valid

- GIVEN an old file with one invalid row
- WHEN it is imported
- THEN nothing is written and the row is reported

#### Scenario: The target has data

- WHEN the target database already has data
- THEN it is refused

#### Scenario: A reference to something deleted

- GIVEN a row that refers to a deleted one
- THEN the reference is cleared, or the row left out if it needs it, with a warning
