# Agents create rules

## Why

An agent can post and correct recurring rules, but not create one. When money taken from the savings is to be put back in installments, the agent can only tell the user which values to type in the web client.

## What Changes

- A new tool, `create_recurring_rule`, for fixed rules and installments.
- It is stricter than the web client: a rule needs an account, installments need their number, and the first month cannot be past, as the entries of every month since then would be created too.
- The same rule twice is refused, unless the agent states that it is another one. The API does so only if asked to, with `refuse_repeated`, as for entries.

Out of scope: deleting and finishing rules, and rules that change by themselves from a given month on.

**Figures that will change:** none by itself.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `agents`: the tool.

## Impact

- `core` and `web-api`: `refuse_repeated` when creating a rule, off by default.
- `mcp-server`: the tool.
