# Design: tools for agents

## Decisions

### An expense is an entry with the expenses tag

Decided with the user on 2026-12-25: everything marked with the tag chosen in the settings, whatever its
category and accounts. It is what the split already counts, so both always give the same figure.

`summarize_entries` therefore gives the expenses apart from the other money that went out. "How much did
we spend on Travel?" is answered with the expenses in that category, and the agent can add that there
are others without the tag, instead of answering zero.

This includes transfers between accounts. Money taken from the savings and put back later is an expense when
it is put back, if that transfer has the tag.

Money that comes from outside is not expected to have the tag: marking it is a mistake to correct in the
entry. The split keeps adding every tagged entry, and does not try to make up for it.

### What agents may see

Decided with the user on 2026-12-25. `list_people` gives only names. `get_split` gives net incomes, as
what a person contributes and has left add up to it anyway. No tool gives gross salaries or tax rates.

### Up to next month

Decided with the user on 2026-12-25. Rules can be posted for the current month and the next, one less than
in the web client. Earlier months are accepted: a rule forgotten in November is still a missing entry,
and the web client does not offer it any more.

### Nothing is edited or deleted

A mistake of an agent is undone in the history, or corrected in the web client, where the household sees
what it does.

### Recording is safe to repeat

Agents try again when an answer gets lost. A rule cannot be posted twice for a month. `create_entry`
refuses an entry with the same date, amount and accounts as an existing one, unless told that it is
another one, and the tools for stocks do the same. The web client keeps accepting them: two equal coffees
on a day are normal.

### The history says who created an entry

`change-history` already keeps the name of the agent of each change, taken from its token. The mark in the
entries reads it from there, so entries need no field of their own.

### The exchange rate is asked for, not guessed

An event in dollars keeps its own rate. The tool requires it, and its description tells the agent to ask
the user instead of using one it remembers.

### Amounts are text, in units

`"1234.56"` with its currency. Cents would sooner or later be read as euros, and numbers with a decimal
point would pass through floats. Dollars are never added to euros: totals are given for each currency.

### Accounts are named, not numbered

Tools take the name or the code of an account, as the household says them. One that does not exist is
refused with the list of those that do.

### The totals come from the application

Agents make mistakes when adding long lists. The tool descriptions tell them to use the totals given.

## Risks

- **What the tools answer goes to the company that runs the agent**, descriptions and notes included.
- **Any valid token can record entries and stock events.** Tools that change data are declared as such, which makes Claude
  Code ask before using them, but this is up to each agent. The history shows what each one did, and undoes
  it.
- **The gain of a sale is computed from all the trades already recorded**, later ones included. An agent that
  records old trades out of order gets wrong gains, as happens today in the web client. The description
  tells it to go from the oldest to the newest.
