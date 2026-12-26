# Add people in the table

## Why

People are added with a form below the table, whose fields repeat its columns.

## What Changes

- The last row of the table is a button, as wide as the table, to add a person. It turns the row
  into one input per column, with two icons, to save (✓) and to cancel (×). Enter saves, and Escape
  cancels.
- The form below the table is gone.
- Every column with an amount has a tooltip that explains it, and clearer names in English.

**Figures that will change:** none.

Out of scope: removing a person, which is not possible today, and adding accounts, trades and other
entries the same way.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-client`: how people are added, and how their columns are explained.

## Impact

- `web-client` only: the tab of the household in the Settings page.
