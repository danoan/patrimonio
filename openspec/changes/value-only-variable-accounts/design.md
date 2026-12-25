# Design: value only variable accounts

## Decisions

### The type is the mark

Decided with the user on 2026-12-25. The alternative was a separate setting on each account, but it
would say the same as `variable`, and the two could disagree.

### Changing the type is refused while there are valuations

Ignoring the valuations instead would change the balance at once, without warning. Deleting them
would lose data that was typed by hand.

### Existing accounts are converted, not refused

An account that has valuations today is being used as a valued one, whatever its type says. The
migration lists the accounts it converts. It cannot restore their former types when undone.

## Open Questions

- **Is there a checking account with valuations in the real data?** If so, it would enter the net worth
  when converted, and the valuations are probably a mistake to delete beforehand. To be checked on
  the real database before the upgrade.
