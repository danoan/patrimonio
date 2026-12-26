# Delta for Web Client

## ADDED Requirements

### Requirement: Tax brackets in the settings

The income tax brackets SHALL be shown in the tab of taxes of the Settings page, with a button that restores those of 2024. The tax page SHALL link to them instead of showing them.

#### Scenario: From the tax page

- WHEN the link to the brackets is followed from the tax page
- THEN the Settings page opens on the tab of taxes, which shows them

#### Scenario: Back to the values of 2024

- GIVEN brackets that were changed through the API
- WHEN the button that restores them is used
- THEN the table shows the brackets of 2024, and changes not yet saved in the other settings are kept
