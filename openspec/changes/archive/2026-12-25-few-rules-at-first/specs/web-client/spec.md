# Delta for Web Client

## ADDED Requirements

### Requirement: Fixed rules and installments apart

Active and finished rules SHALL each be divided into fixed ones, shown first, and installments, shown one kind at a time. Each kind SHALL be filtered by the categories of its own rules, and say so when there is no rule.

#### Scenario: Looking at the installments

- GIVEN the active fixed rules are shown
- WHEN "Installments" is chosen
- THEN the active installments are shown instead

### Requirement: Few rules at first

A table of rules SHALL show 5 of those that match its filter, the ones pending this month first. If there are more, its last row SHALL say how many, and show up to 20 when clicked, then 20 more each time. When all are shown, it SHALL go back to 5. What is shown SHALL stay the same when a rule is changed.

#### Scenario: Eighteen rules

- GIVEN 18 active fixed rules
- WHEN the last row, "Show more (13)", is clicked
- THEN the 18 are shown, and the last row is "Show less"

#### Scenario: More than twenty

- GIVEN 45 active fixed rules, of which 5 are shown
- WHEN the last row is clicked twice
- THEN 40 are shown, and the last row says that 5 are left

#### Scenario: Five or fewer

- GIVEN 5 active fixed rules
- THEN all are shown, without that row

## REMOVED Requirements

### Requirement: Only tables with rules

**Reason**: each kind is shown by itself, so an empty one no longer takes up space.
**Migration**: none.
