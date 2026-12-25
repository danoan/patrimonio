# History of changes, with undo

## Why

Nothing tells what was changed in the household's data, when, or by whom, and most changes cannot be
taken back: a deleted entry is gone. This matters more once agents can change data too.

## What Changes

- Every change is recorded, whether it comes from the web client, an agent or the CLI: when, who, what
  it did, and the values before and after.
- The settings get a tab, **History**, with the changes, the newest first.
- Each change can be undone from there, unless a later one depends on it. What was done together is
  undone together: posting eight rules at once is one change.
- Undoing is a change like the others: it is recorded, and can be undone.

**Figures that will change:** none.

Out of scope:

- Going back to a moment, undoing everything since then. Changes are undone one by one, newest first if
  they depend on each other.
- Undoing from the notification that follows an action.
- Tools for agents to read the history or undo. It holds salaries.

## Capabilities

### New Capabilities

- `history`: what is recorded, and what can be undone.

### Modified Capabilities

- `web-client`: the new tab of the settings.

## Impact

- `core`: a model, a repository and a service; a storage that records what goes through it.
- `connectors`: a migration that adds a table, and the repository.
- `web-api`: operations to list and undo, and a header in which the MCP server names the agent.
- `web-client`: the tab. `cli`: its changes are recorded as its own. `mcp-server`: nothing until it has
  tools that change data (`agent-tools`).
