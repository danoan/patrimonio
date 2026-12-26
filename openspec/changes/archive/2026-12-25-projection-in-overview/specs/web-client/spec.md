# Delta for Web Client

## ADDED Requirements

### Requirement: Projection in the overview

The overview SHALL end with the projection of the next 24 months, or of 12 or 36 if the user chooses so.

#### Scenario: Another number of months

- WHEN 12 months are chosen
- THEN the projection shows 12 months, and the rest of the page does not change

#### Scenario: The former address

- WHEN `/projection` is opened
- THEN the overview opens at the projection
