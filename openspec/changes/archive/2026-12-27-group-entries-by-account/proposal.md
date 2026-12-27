# Group entries by account

## Why

The rules can be grouped by account, which tells what a month should look like. What went through each
account in fact, with the entries that no rule creates and the amounts that were not the usual ones,
can only be seen one account at a time.

Rules can be posted ahead, but the entries of next month are only found with custom dates.

## What Changes

- The entries are shown in a list, or grouped by account: for each one, the money that came in, that
  went out, and the difference, with its entries. The dates, the text, the category and the account
  chosen apply to both.
- The recurring rules are no longer grouped by account.
- The entries of next month are one click away, as those of last month and of the current one.

A transfer is in the groups of both accounts, and entries to resolve are included: otherwise the
groups would not tell what happened in an account. Money from outside, or that goes there, has no
group of its own. In the groups, nothing is edited: this is done in the list.

**Figures that will change:** none.

Out of scope: next month in the Split page, and editing in the groups.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `transactions`: what went through each account.
- `web-client`: the groups move from the rules to the entries, and next month can be chosen.

## Impact

- `core` and `web-api`: `GET /transactions/by-account` is new, and `account_groups` leaves
  `GET /recurring-rules/overview`.
- `web-client`: the Transactions page.
