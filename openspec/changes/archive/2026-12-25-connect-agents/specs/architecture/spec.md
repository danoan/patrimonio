# Delta for Architecture

## ADDED Requirements

### Requirement: The MCP server only talks to the web API

The MCP server MUST obtain and change data only through the web API. It MUST NOT depend on `connectors`.

#### Scenario: The MCP server has no database settings

- GIVEN an MCP server configured with nothing but the address of the API
- WHEN an agent connects with its token
- THEN it is recognized
