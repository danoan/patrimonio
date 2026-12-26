# Delta for Web Client

## ADDED Requirements

### Requirement: Settings in tabs

The Settings page SHALL be divided into three tabs: taxes, split and household. Each one SHALL have its own address.

#### Scenario: Opening the settings

- WHEN the Settings page is opened from the sidebar
- THEN the tab of taxes is shown, and the settings of the other two are hidden

#### Scenario: Reloading

- GIVEN the tab of the split is open
- WHEN the page is reloaded
- THEN the same tab is shown

#### Scenario: No people yet

- GIVEN a household without people
- WHEN the link to set them up is followed from the split page
- THEN the Settings page opens on the tab of the household
