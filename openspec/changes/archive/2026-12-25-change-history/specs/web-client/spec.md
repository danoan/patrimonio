# Delta for Web Client

## MODIFIED Requirements

### Requirement: Settings in tabs

The Settings page SHALL be divided into five tabs: taxes, split, household, agents and history. Each one SHALL have its own address.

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

### Requirement: History in the settings

The tab of the history SHALL list the changes, the newest first, in pages, each with its date and time, who made it, a sentence that says what it did, and a button to undo it, which asks for confirmation. A change opens to show the values before and after. The list can be limited to the changes of the web client, the CLI or one agent. Undoing takes effect at once, without the button that saves the settings.

#### Scenario: Undoing

- GIVEN a deleted entry
- WHEN its change is undone and confirmed
- THEN a message says so, the change is shown as undone, and the undoing is at the top of the list

#### Scenario: A later change depends on it

- WHEN a change that cannot be undone yet is undone
- THEN a message names the later change, and nothing else happens

#### Scenario: What an agent did

- WHEN the list is limited to "Claude Code"
- THEN only its changes are shown
