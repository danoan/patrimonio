# Tidy the transactions

## Why

Each row has the same red flag, notes and bin, used or not, so they say nothing. The rules show codes
for accounts that have a name everywhere else, and "ok" for several situations. Cells can be reached
with the keyboard but not opened, and the page is twice as wide as a phone.

## What Changes

- The icons of a row are shown when it is pointed at. Those in use, a flag or a note, are always shown.
- Rules show the names of the accounts, and what happened to them this month: pending, posted, skipped,
  finished, or the month they start.
- One word for each thing: what is recorded is an "entry" ("movimento"), in every page.
- Enter opens the cell that has the focus, and the focus goes back to it afterwards.
- The button that removes a note says so.
- Every page is as wide as the screen of a phone, where entries are shown as cards.

**Figures that will change:** none.

Out of scope: the levels of controls above the rules.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-client`: rows, statuses, keyboard and small screens.

## Impact

- `core` and `web-api` (`handled` in `GET /recurring-rules/overview`) and `web-client`.
