# Choose the rules to post

## Why

One click on a month posts all its pending rules, up to dozens of entries, without showing them. Bills
that vary, such as electricity, have to be posted and then corrected.

## What Changes

- The dialog to post lists the pending rules of a month, all ticked, with their total in, out and
  between accounts. Those not ticked stay pending.
- The amount of each can be changed for that month only.
- "Post" is the only word for it: "apply" is gone.

**Figures that will change:** none.

Out of scope: undoing a posting.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `recurring-rules`: posting some of the pending rules, with another amount.
- `web-client`: the dialog.

## Impact

- `core`, `web-api` (an optional `amounts` in `POST /recurring-rules/post-pending`) and `web-client`.
