# One save button for the settings

## Why

Each tab of the Settings page has its own save button, and nothing shows whether there is something
to save.

## What Changes

- One button, next to the title of the page, saves the changes of every tab. It is faded, and does
  nothing, until something differs from what is saved.
- Only what was changed is saved, so that two people with the page open do not undo each other's
  changes.
- If one value is refused nothing is saved, and the message names the setting, which may be in
  another tab.
- Enter in a field does the same as the button. Clicking a suggested tag only fills in the field.

**Figures that will change:** none.

Out of scope: the table of people, whose cells keep being saved one by one, as in the other tables.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-client`: how settings are saved.

## Impact

- `web-client` only.
