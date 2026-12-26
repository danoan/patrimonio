# Delta for Web Client

## ADDED Requirements

### Requirement: Choosing the rules to post

The dialog to post recurring rules SHALL list those pending in a month, in order of their day, all ticked, with an amount that can be changed. It SHALL open on the first month offered that has any, and show the totals and the number of the ticked ones. Nothing SHALL be posted before its button is clicked.

#### Scenario: All but one

- GIVEN 19 rules are pending in January
- WHEN January is chosen, one rule is unticked and "Post (18)" is clicked
- THEN 18 entries are created, and one rule is still pending in January

#### Scenario: None ticked

- WHEN no rule is ticked
- THEN the button cannot be clicked
