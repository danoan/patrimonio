# Agents Specification

## Purpose

How programs such as Claude connect to the household's data: the MCP server they talk to, and the
tokens that let them in. A valid token opens every tool. The only tool so far confirms the connection.

## Requirements

### Requirement: Adding an agent

An agent SHALL be added with a name. It gets a client id of its own and an access token, which is given only in answer to that request.

#### Scenario: A new agent

- WHEN an agent named "Claude Code" is added
- THEN it has a client id that starts with `claude-code-`, and a token

#### Scenario: Two with the same name

- GIVEN an agent named "Claude Code"
- WHEN another one with that name is added
- THEN their client ids and tokens are different

#### Scenario: No name

- WHEN an agent is added with a blank name
- THEN it is refused

### Requirement: Tokens cannot be read back

The system MUST NOT store a token, only what is needed to recognize it.

#### Scenario: A lost token

- GIVEN an agent whose token was lost
- WHEN the agents are listed
- THEN no token is shown, and the way out is to revoke that agent and add another one

### Requirement: Only known agents

The MCP server MUST refuse, with the status 401, any request without the token of an agent. With one, every tool SHALL be available, whichever agent it is.

#### Scenario: A wrong token

- WHEN a request is made without a token, or with one that is not of any agent
- THEN the answer is 401, and nothing about the household

#### Scenario: Two agents

- GIVEN two agents, each with its token
- WHEN each one lists the tools
- THEN both get the same ones

#### Scenario: The API is down

- GIVEN the web API is not running
- WHEN an agent makes a request
- THEN it is refused with an error, and not let in

### Requirement: Revoking an agent

Revoking an agent SHALL make its token useless from the next request on, without affecting the others.

#### Scenario: One of two

- GIVEN two connected agents
- WHEN one is revoked
- THEN its next request is answered with 401, and the other one still works

### Requirement: Last use

The system SHALL keep when each agent was last recognized, to the minute.

#### Scenario: Never used

- WHEN an agent was added but has not connected yet
- THEN it is shown as never used

### Requirement: Confirming the connection

The MCP server SHALL offer a tool that tells an agent that it is connected, and under which name and client id.

#### Scenario: Asking Claude Code

- GIVEN Claude Code connected with the token of the agent "Claude Code"
- WHEN it uses the tool
- THEN it gets the name "Claude Code" and its client id

### Requirement: Local by default

The MCP server SHALL only accept connections from the computer it runs on, unless configured otherwise, and MUST refuse requests from web pages of other sites.

#### Scenario: A page open in the browser

- GIVEN the MCP server running on this computer
- WHEN a page of another site sends it a request
- THEN it is refused
