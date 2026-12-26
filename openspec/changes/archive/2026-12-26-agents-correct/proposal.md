# Agents correct entries and rules

## Why

An agent can record an entry, but not correct it, nor write a note about it or change a rule when the rent goes up. The user has to do it in the web client. Since then the history keeps what everything was before, so a wrong correction can be undone.

## What Changes

- Three new tools: `update_entry`, `update_recurring_rule` and `add_note`.
- They change only what is given. To leave something empty has to be asked for by its name.
- The answer has the entry or rule before and after, so that the agent can tell what it did.
- An agent cannot leave a rule without any account.

Out of scope: deleting, resolving entries, creating and finishing rules, and correcting stock events.

**Figures that will change:** none by itself.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `agents`: the tools.

## Impact

- `mcp-server`: the tools, over what the API already has.
