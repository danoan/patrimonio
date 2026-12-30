# Delta for Web Client

## MODIFIED Requirements

### Requirement: Projection in the overview

The overview SHALL end with the projection of the next 24 months, or of 12 or 36 if the user chooses so: the expected total of each tier in the last month, the range of the grand total, a chart with the cautious, expected and optimistic total of each month, and what the change is made of.

#### Scenario: Another number of months

- WHEN 12 months are chosen
- THEN the projection shows 12 months, and the rest of the page does not change

#### Scenario: The former address

- WHEN `/projection` is opened
- THEN the overview opens at the projection

#### Scenario: A point of the chart

- WHEN the mouse is over a month of the projection
- THEN its expected total is shown, with the cautious and the optimistic ones

### Requirement: Settings in tabs

The Settings page SHALL be divided into seven tabs: taxes, split, projection, categories, household, agents and history. Each one SHALL have its own address.

#### Scenario: Opening the settings

- WHEN the Settings page is opened from the sidebar
- THEN the tab of taxes is shown, and the settings of the others are hidden

#### Scenario: Reloading

- GIVEN the tab of the split is open
- WHEN the page is reloaded
- THEN the same tab is shown

#### Scenario: No people yet

- GIVEN a household without people
- WHEN the link to set them up is followed from the split page
- THEN the Settings page opens on the tab of the household

## ADDED Requirements

### Requirement: Explained projection

The projection SHALL have a help button that opens an explanation of how it is computed, in the user's language: where it starts, what each month adds, what the range means and what it cannot know. It SHALL say which months were averaged, how much came in and went out per month, and which tag leaves entries out.

#### Scenario: Opening the help

- GIVEN irregular money in the last 6 complete months
- WHEN the help button is pressed
- THEN a dialog tells the first and the last of these months, and the two averages

#### Scenario: Nothing to average

- GIVEN no entries in past months
- WHEN the help button is pressed
- THEN the dialog says that there are no past months to average yet

### Requirement: Expected return in the page of an account

The page of an account SHALL show its expected yearly return, and let it be changed, except for checking accounts, which the projection leaves out.

#### Scenario: Setting it

- WHEN `3,5` is saved as the expected return of an account
- THEN the field shows `3,50`, and the projection of the overview uses it

#### Scenario: Not a rate

- WHEN `abc` is saved
- THEN it is refused with a message next to the field, and the return stays the same

### Requirement: Choosing the tag of exceptional entries

The tag of the entries that the projection leaves out SHALL be chosen in the settings, in the same way as the fixed expenses tag. It may be empty.

#### Scenario: Choosing it

- GIVEN the tag `one-off`
- WHEN `one` is typed in the field, and the suggestion is chosen and saved
- THEN the average of the irregular money no longer counts the entries with that tag
