# Delta for Example database

## ADDED Requirements

### Requirement: Example data

The CLI SHALL create a separate SQLite database with two years of data of an invented couple, ending on the current day, with something to show in every page. It MUST NOT read or change the configured database, nor an existing file.

#### Scenario: Trying the application

- WHEN `patrimonio db example` runs
- THEN `example.db` is ready to be named in `DATABASE_URL`

#### Scenario: The file exists

- GIVEN a file `example.db`
- WHEN `patrimonio db example` runs
- THEN it is refused, and the file stays the same
