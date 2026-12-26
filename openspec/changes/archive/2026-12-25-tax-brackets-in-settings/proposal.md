# Tax brackets in the settings

## Why

The tax page ends with the table of brackets, which rarely changes and is a setting, not a result.

## What Changes

- The table of brackets, and the button that restores the values of 2024, move to the tab of taxes in
  the Settings page. The tax page links to them.
- Restoring the values updates the table at once. Until now the page had to be reloaded.

**Figures that will change:** none.

Out of scope: editing the brackets in the table, which is possible today only through the API.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-client`: where the tax brackets are shown.

## Impact

- `web-client` only.
