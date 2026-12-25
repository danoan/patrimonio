# Clearer form for rules

## Why

The dialog to add a recurring rule shows eleven fields at once, without explaining any. Some do not
apply to the chosen type, and what others do is a surprise: a first month in the past creates entries.

## What Changes

- The form has three tabs: payment, schedule and details. Only the first has fields without a value
  that a fixed rule needs, so it can be created from any of them.
- Each field has a description below it, and a tooltip if there is more to say.
- The two types are choices that say what they do. The last month is only asked for fixed rules, and
  the number of installments, now needed, for installments.
- The first month is the current one unless another is chosen.
- The page of an account has the same form.
- The entries of past months that a new rule creates show up in the other tab without a reload.

**Figures that will change:** none.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-client`: the form of a recurring rule.

## Impact

- `web-client` only.
