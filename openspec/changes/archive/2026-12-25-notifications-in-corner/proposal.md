# Notifications in the corner of the page

## Why

Most changes are saved without a word. The Settings page says "Saved" next to the field, and errors
appear at the bottom, in the middle, where they stay even after the next attempt succeeds.

## What Changes

- Everything the user has to know, but not to answer, is shown in one panel at the bottom right, which
  disappears by itself: what was saved or removed, for 2.5 seconds, and errors, for 6.
- This covers every page, not only Settings.
- It also tells when the web client itself does not answer, which was silent.

What needs an answer stays where it is: questions before removing something, errors inside a cell
being edited or an open dialog, and the banner of pending rules.

**Figures that will change:** none.

Out of scope: undoing from the panel, and keeping a history of notifications.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-client`: how the user is told about the result of an action.

## Impact

- `web-client` only.
