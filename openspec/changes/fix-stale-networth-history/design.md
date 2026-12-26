# Design: fix the stale net worth history

## Context

`monthly_history` computes each month by asking for the balance of each account at its end, which is
several queries per account and month. The saved totals were there to avoid that.

Measured on SQLite with 10 years of data (10 accounts, 7 200 transactions):

| what                                   | time   |
|----------------------------------------|--------|
| history, every month already saved     | 0.1 s  |
| history, nothing saved                 | 2.3 s  |
| only reading all the transactions once | 0.1 s  |

## Goals / Non-Goals

- Goal: the history always agrees with the balances of the accounts at each month.
- Goal: the overview stays about as fast as today.
- Non-goal: changing what counts toward the totals, other than the open question below.

## Decisions

### Compute everything in one pass, and save nothing

Read accounts, valuations and transactions once, then go through the months in order, keeping a
running ledger balance per account. A month uses the latest valuation up to it, if any, and the
running balance otherwise.

Alternative: keep the saved totals, and delete those from the affected month on at each change. Every
operation that touches a transaction, a valuation or an account would have to remember to do it, now
and in the future. Forgetting one brings this bug back.

### Same rules as the balance of an account

The single pass repeats the rules of `balances.balance` (valuation first, zero before the opening
month). A test compares both, for every account and month of a varied ledger, so that they cannot
drift apart.

## Risks / Trade-offs

- Moving an account to another tier moves its past too, since tiers have no history. Saved months
  used to keep the old tier.
- The time grows with the number of transactions, at about 0.1 s per 7 000.

## Open Questions

- **Should deactivated accounts count in past months?** Today they are left out of any month computed
  after they were deactivated, but remain in months saved before. Computing everything each time
  would remove them from the whole history. Proposed: count them in past months, as the money was
  there, and leave them out of the current one, as today.
