# Delta for Web Client

## ADDED Requirements

### Requirement: Agents in the settings

The tab of agents SHALL list them with their name, client id, and when they were added and last used. One is added in the last row of the table, by its name, and revoked with a button that asks for confirmation. Both take effect at once, without the button that saves the settings.

#### Scenario: Adding Claude Code

- WHEN "Claude Code" is typed in the last row, followed by Enter
- THEN a dialog shows its token, the address of the MCP server and the command that connects Claude Code, each with a button to copy it
- AND it says that the token will not be shown again

#### Scenario: The dialog was closed

- WHEN the dialog is closed and the page is loaded again
- THEN the agent is in the table, and its token is nowhere in the page

#### Scenario: Revoking

- WHEN the button to revoke an agent is clicked and confirmed
- THEN it leaves the table

## MODIFIED Requirements

### Requirement: Settings in tabs

The Settings page SHALL be divided into four tabs: taxes, split, household and agents. Each one SHALL have its own address.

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
