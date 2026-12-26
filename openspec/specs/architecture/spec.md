# Architecture Specification

## Purpose

How the application is divided, and which part may depend on which. The six packages live under
`packages/`:

```
browser → web-client ┐
agents → mcp-server ─┴→ web-api ┐
                                ├→ core ←─ implements storage ─ connectors → SQLite or Postgres
                terminal → cli ─┘
```

`core` holds the models, input schemas and all the logic. The others are ways to reach it
(`web-api`, `web-client`, `mcp-server`, `cli`) or places to keep its data (`connectors`).

## Requirements

### Requirement: Core works as a library

`core` MUST be usable by itself, without a database, a web framework or the other packages.

#### Scenario: Only core is installed

- GIVEN an environment where only the `core` package is installed
- WHEN a program creates an account and records a transaction on the in-memory storage
- THEN the balance is computed, with no database and no server

### Requirement: Rules live in core

Every domain rule and calculation SHALL be enforced by `core`, so that it holds whichever interface is used.

#### Scenario: The same rule through two interfaces

- GIVEN a recurring rule already posted for a month
- WHEN it is posted again for that month, through the API or through the CLI
- THEN both refuse, with the same message

### Requirement: The web client only talks to the web API

The web client MUST obtain and change data only through the web API. It MUST NOT depend on `connectors`.

#### Scenario: The web client has no database settings

- GIVEN a web client configured with nothing but the address of the API
- WHEN a page is opened
- THEN it shows the data the API returns

### Requirement: Storages are interchangeable

`core` SHALL define the storage interface, and every implementation (in memory, SQLite, Postgres) MUST give the same results for the same operations.

#### Scenario: One set of storage tests

- WHEN the storage contract tests run
- THEN the same tests pass on each implementation

### Requirement: One operation, one transaction

Each API request and each CLI command SHALL run in one storage transaction, opened by the interface and never by `core`. If any part fails, nothing is kept.

#### Scenario: An operation fails halfway

- GIVEN an operation that has already written something
- WHEN a later step of it is refused
- THEN the stored data is the same as before the operation

### Requirement: The MCP server only talks to the web API

The MCP server MUST obtain and change data only through the web API. It MUST NOT depend on `connectors`.

#### Scenario: The MCP server has no database settings

- GIVEN an MCP server configured with nothing but the address of the API
- WHEN an agent connects with its token
- THEN it is recognized
