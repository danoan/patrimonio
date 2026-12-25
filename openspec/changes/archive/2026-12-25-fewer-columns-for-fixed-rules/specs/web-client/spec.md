# Delta for Web Client

## ADDED Requirements

### Requirement: Columns of the recurring rules

The tables of fixed rules SHALL show their first month, and neither their day, period nor progress. Those of installments SHALL show the day, the period and how many are left. The day of any rule SHALL be changed in its settings.

#### Scenario: A fixed rule with an end

- GIVEN a fixed rule from January to August
- THEN its row shows January, and the tooltip says that it ends in August

#### Scenario: Changing the day of a fixed rule

- WHEN the settings of a fixed rule are saved with the day 12
- THEN it is posted on the 12th from then on
