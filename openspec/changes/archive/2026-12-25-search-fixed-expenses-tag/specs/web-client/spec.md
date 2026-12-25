# Delta for Web Client

## ADDED Requirements

### Requirement: Settings show their saved value

The field of a setting SHALL show the value that is saved, without repeating it elsewhere.

#### Scenario: The rate is saved

- WHEN `0.28` is saved as the PFU rate
- THEN the field shows `0.28`

### Requirement: Choosing the fixed expenses tag

The fixed expenses tag SHALL be typed in a field that suggests the existing tags closest to the text, ignoring accents, missing letters and small typos. Pressing Enter saves the text typed, creating the tag if it does not exist. A suggestion can also be chosen, with the mouse or the arrow keys.

#### Scenario: A few letters

- GIVEN the tags `casa` and `fixo`
- WHEN `cas` is typed
- THEN `casa` is suggested, and `fixo` is not

#### Scenario: A new tag

- GIVEN no tag `viagem`
- WHEN `viagem` is typed, followed by Enter
- THEN `viagem` is the fixed expenses tag, and is suggested from then on

#### Scenario: An existing tag in capital letters

- GIVEN the tag `casa`
- WHEN `CASA` is typed, followed by Enter
- THEN `casa` is the fixed expenses tag, and no other tag is created

#### Scenario: Nothing typed

- WHEN the field is emptied, followed by Enter
- THEN there is no fixed expenses tag

#### Scenario: More than one tag

- WHEN `casa, fixo` is typed, followed by Enter
- THEN it is refused with a message in the user's language
