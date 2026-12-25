# Design: history of changes

## Decisions

### Recorded by the storage, not by each operation

Everything is written through `save` and `delete` of the repositories. A storage that wraps the real one
notes each row before and after, and adds one record to the history in the same transaction. So no
operation can be forgotten, future ones included, and a change that fails leaves no record.

The alternative, a call in each service, would be missed sooner or later.

### Undo puts the rows back

Each row of the change goes back to its earlier value: a created one is deleted, a deleted one returns
with its id, a changed one gets its old values. No operation needs an undo of its own.

It is refused, naming the later change, if one of the rows was changed since, or if something recorded
since refers to a row that would be deleted. Undoing that one first clears the way.

One case is not visible in the rows: the gain of a sale is computed from the trades before it and kept.
Undoing a trade is therefore refused if the same stock was sold later, or if more shares would then have been
sold than bought.

### What is not recorded

- Requests that only read. Opening the page of the income tax stores the default brackets if there are none.
- When an agent was last used, and the saved totals of past months: nobody decided them.
- The token of an agent, not even its hash. Adding and revoking agents is listed, but cannot be undone: a
  revoked token must stay useless.
- What does not go through the application: the import from the first version, the example database and
  schema upgrades.

### Who made a change

The API trusts its clients, as it does today. The MCP server sends the client id of the agent it recognized
by its token, in the header `X-Agent`, and the name is copied, as revoking deletes the agent. The API does not know which of the two people
uses the web client, so its changes say "web client".

### Kept forever, undone one by one

Decided with the user on 2026-12-25. The history is small text, and an old change can matter. Going back to
a moment was left out: it would also discard the good changes made since.

### After a schema upgrade

Rows are kept as JSON. A change recorded with columns that no longer fit is still listed, but cannot be
undone.

## Risks

- **What was deleted can still be read in the history**, old salaries and notes included.
- Saving two settings with one button makes two requests, so they are two changes in the list. The same
  goes for a trade with a new ticker.
- Until `fix-stale-networth-history` is done, undoing something of a past month does not correct the
  chart of the overview.
