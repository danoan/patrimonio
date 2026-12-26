# Delta for Web Client

## ADDED Requirements

### Requirement: One button saves the settings

The Settings page SHALL have a single button that saves the changes made in all its tabs, and only those. It SHALL be faded and disabled while there is nothing to save. The table of people is not included: it saves each cell when it is edited.

#### Scenario: Something changes, and changes back

- GIVEN a saved PFU rate of `0.30`
- WHEN `0.31` is typed, then `0.30` again
- THEN the button is enabled, then faded again

#### Scenario: Changes in two tabs

- GIVEN a new PFU rate was typed, and then a new fixed expenses tag, in another tab
- WHEN the button is used
- THEN both are saved, and the button is faded

#### Scenario: Two people at once

- GIVEN two open Settings pages, and a PFU rate saved from the first
- WHEN only the tag is changed and saved from the second
- THEN the PFU rate saved from the first is kept

#### Scenario: One of the values is refused

- GIVEN a new tag was typed, and `7` as the PFU rate
- WHEN the button is used
- THEN a message says what is wrong with the PFU rate, and neither is saved
