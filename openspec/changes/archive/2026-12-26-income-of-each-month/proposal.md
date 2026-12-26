# The income of each month in the split

## Why

The split uses the salary of today for any month, so the personal money of past months changes with
each raise. What each person had in a month cannot be known later.

The payslips already say what was earned in each month.

## What Changes

- The split takes the income of each person from their payslip of that month. Without one, it uses the
  closest payslip or, if there is none at all, the amounts in the settings, and says that it is an
  estimate.
- For dates in several months, the incomes of all of them are added, whole.
- The Split page has a chart for each person with their personal money in each of the last 12 months.
- The personal money in the overview, and what agents get, follow the same rule.

Nothing more is stored: correcting an entry or adding a payslip corrects its month.

**Figures that will change:** the split and the personal money of past months whose payslips differ
from the latest one, and those of custom dates that cover several months, which compared the costs of
all of them with one salary.

Out of scope: income that is not in a payslip.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `household`: the income of a month, and personal money by month.
- `web-client`: the charts and the notes on estimates.
- `agents`: the split says if an income is an estimate.

## Impact

- `core`: `services/division.py`.
- `web-api`: `GET /split` has the amounts of the dates asked for, and `GET /split/months` is new.
- `web-client`, `mcp-server`: they show them.
- No change to the database.
