# Search or create the fixed expenses tag

## Why

The tag of the fixed expenses is chosen from a list with the tags of the recurring rules. If no rule
has one yet, there is nothing to choose, and there is no way to add one. Below each setting, a
"current value" also repeats what the field already shows.

## What Changes

- The list becomes a text field that suggests existing tags while typing, forgiving accents, missing
  letters and small typos.
- Pressing Enter saves what was typed. If no such tag exists, it is created.
- The tags of transactions are suggested too, not only those of rules.
- The "current value" lines are gone.

**Figures that will change:** none by itself. As before, fixed costs are zero until a transaction has
the chosen tag, which is the case of a tag just created.

Out of scope: suggesting tags in the forms of rules and transactions, and renaming tags.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-client`: how settings are shown, and how the tag is chosen.
- `household`: the chosen tag does not have to be in use yet.

## Impact

- `core` and `connectors`: a query for the tags of transactions; the tag is trimmed, and refused if it
  has a comma, which separates one tag from the next. No migration.
- `web-api`: `available_tags` of `/settings` also has the tags of transactions and the chosen one.
- `web-client`: the Settings page.
