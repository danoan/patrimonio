# Connect agents

## Why

Agents such as Claude cannot use the household's data. MCP is the protocol they speak, and before giving
them anything to do, there has to be a way to connect them, to tell them apart, and to disconnect them.

## What Changes

- A new MCP server, the sixth package, that agents connect to with an access token. It is the way in for
  every agent, on this computer or not, and a valid token gives access to all its tools.
- A new tab in the settings, "Agents", lists the agents. One is added by giving it a name, and is
  removed by revoking it.
- The token is shown once, when the agent is added, with the command that connects Claude Code.
- One tool to begin with, which confirms the connection. It reads none of the household's data.

**Figures that will change:** none.

Out of scope, each for a change of its own:

- tools that read or change the household's data;
- Claude on the web, desktop and phone, which needs the MCP server to be on the internet, and so its
  part in `docker/docker-compose.yml`;
- signing in with OAuth.

## Capabilities

### New Capabilities

- `agents`: adding, recognizing and revoking agents, and the MCP server they connect to.

### Modified Capabilities

- `architecture`: the MCP server only talks to the web API.
- `web-client`: the tab of agents in the settings.

## Impact

- `core`: a model, its repository in the storage interface, and a service.
- `connectors`: a table, with its migration.
- `web-api`: operations to list, add, revoke and recognize agents.
- `mcp-server`: new, on port 8002, with the official Python library (`mcp`, version 2).
- `web-client`: the tab, and a setting for the address of the MCP server (`MCP_URL`).
