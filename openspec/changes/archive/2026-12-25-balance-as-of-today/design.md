# Design: balance as of today

## Decisions

### Today is a date, not the end of the month

Decided with the user on 2026-12-25. The balance as of the end of the month was the alternative, but a
rent dated on the 28th would then be gone from the account on the 1st.

"Today" is the date of the computer that runs the API (`TZ` in the Docker deployment).

### The history ends today

The last point of the chart would otherwise disagree with the totals shown above it. The past months
stay as of their last day.

### The projection starts at the end of this month

It starts from what is recorded up to the last day of the current month, and adds to each later month
the entries recorded in it. A rule is applied to a month only if it was neither posted nor skipped for
it: its entry is already there.

## Risks

- `fix-stale-networth-history` changes the same requirement about the history. Whichever is done second
  has to be adapted to the first.
