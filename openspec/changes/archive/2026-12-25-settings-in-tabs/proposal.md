# Settings in tabs

## Why

The Settings page shows everything one below the other, although its settings are about different
things.

## What Changes

- The page is divided into three tabs, each with the settings it already had:
  - **Taxes** (*Impostos*): the PFU rate.
  - **Split** (*Divisão*): the tag of the fixed expenses.
  - **Household** (*Família*): the people and their income.
- Each tab has its own address, so it stays open after a reload and can be linked to. The pages that
  ask to set up people first link to **Household**.

**Figures that will change:** none.

Out of scope: new settings, and moving here those of other pages, such as the tax brackets.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-client`: how the Settings page is organized.

## Impact

- `web-client` only: the page, its texts, and the script of the tabs that other pages already use.
