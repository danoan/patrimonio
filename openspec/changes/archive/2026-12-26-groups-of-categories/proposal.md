# Groups of categories

## Why

With detailed categories, the overview shows what each one costs, but not the balance between what is
saved, what is needed and what is enjoyed.

## What Changes

- Every category belongs to one of three fixed groups: savings, expenses or leisure. A category is in
  expenses until another group is chosen for it.
- The group of each category is chosen in a new tab of the settings.
- The overview shows the expenses of the month by group, as a pie chart next to the bars by
  category, for the same month.
- Leisure also has what the split leaves to each person, their personal money, so that the pie is
  about the whole income. It is told apart below it, as the bars do not have it.

- Browsers check whether the styles and scripts have changed, instead of using old ones for some time
  after an update. Without this, the pie would have no colors at first.

**Figures that will change:** none.

Out of scope: adding or renaming groups, and letting agents read or choose them.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `transactions`: categories have a group.
- `web-client`: the pie chart, and the choice of groups in the settings.

## Impact

- `core`: a new entity, its repository and service. It is kept in the history like any other.
- `connectors`: a table for it, with a migration.
- `web-api`: reading and choosing the groups.
- `web-client`: the overview, which also reads the split, and the settings.
