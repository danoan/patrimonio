# Tools for agents

## Why

Agents can connect, but there is nothing for them to do. The household wants to ask them about its
people, recurring rules, entries, expenses and balances, and to have them record entries and stock events,
and post rules.

## What Changes

Eight tools that read:

| Tool | Answers |
|---|---|
| `list_people` | Who is in the household |
| `list_recurring_rules` | The rules: fixed or installments; active, finished, or pending in a month |
| `list_categories_and_tags` | The words in use, and how often |
| `summarize_entries` | How much, in all or by category, tag, month or account |
| `find_entries` | Which entries, those to resolve included |
| `get_entry` | One entry with its notes, how it was resolved, and the rule it came from |
| `get_split` | What each person contributes to the expenses of a month, and has left |
| `get_balance` | The balance of one account, or of all |

And four that change data:

| Tool | Does |
|---|---|
| `create_entry` | Records an entry |
| `post_recurring_rules` | Posts chosen pending rules, up to next month |
| `record_eur_trade` | Adds a purchase or a sale to the table of stocks in euros |
| `record_usd_event` | Adds a vesting or a sale to the table of US stocks |

In the web client:

- an entry created by an agent says which one, even after the agent is revoked;
- the search of entries also looks inside their notes.

**Figures that will change:** none.

Needs two changes first: `balance-as-of-today`, so that rules posted for next month leave today's balances
alone, and `change-history`, which records what each agent does and can undo it.

Out of scope: editing or deleting anything, reading stocks, net worth and taxes, and accounts other than their
balance.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `agents`: the tools.
- `transactions`: who created an entry, and the filters of the list.
- `web-client`: entries created by an agent.

## Impact

- `core`: totals of entries; the use of categories and tags; more filters.
- `connectors`: the filters. No migration.
- `web-api`: operations for the totals and for the use of categories and tags.
- `mcp-server`: the tools. Like today, it only talks to the web API.
- `web-client`: the entries and the statement of an account.
