# Delta for Household

## MODIFIED Requirements

### Requirement: What counts as fixed costs

Fixed costs SHALL be the transactions dated in the period that carry the tag chosen in the settings. The tag does not have to be in use yet. Without a chosen tag they are zero.

#### Scenario: Rent is tagged

- GIVEN the chosen tag is `fixed`, and a rule for the rent carries it
- WHEN the rent is posted
- THEN it counts as a fixed cost of its month

#### Scenario: A tag not used yet

- GIVEN the chosen tag is `viagem`, and no transaction carries it
- THEN fixed costs are zero
