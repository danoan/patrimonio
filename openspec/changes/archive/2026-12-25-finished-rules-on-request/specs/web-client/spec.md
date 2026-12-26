# Delta for Web Client

## ADDED Requirements

### Requirement: Finished rules on request

Finished recurring rules SHALL be hidden behind a title that says how many there are, and shown when it is clicked. They SHALL then stay shown while rules are changed.

#### Scenario: Editing a finished rule

- GIVEN two finished rules, shown after a click on "Finished (2)"
- WHEN the category of one of them is changed
- THEN they are still shown
