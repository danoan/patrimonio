# Delta for Web Client

## ADDED Requirements

### Requirement: Button to finish a fixed rule

Each active fixed rule that has started SHALL have a button to finish it, after a confirmation. If the rule is pending for the current month, the confirmation SHALL say that it will not be posted.

#### Scenario: The gym membership ends

- WHEN the button of an active fixed rule is clicked and confirmed
- THEN it moves to the finished rules, with the current month as its end

## MODIFIED Requirements

### Requirement: Columns of the recurring rules

The tables of fixed rules SHALL show their first month, and neither their day, period nor progress; the finished ones SHALL also show their last month. Those of installments SHALL show the day, the period and how many are left. The day of any rule SHALL be changed in its settings.

#### Scenario: A fixed rule with an end

- GIVEN an active fixed rule from January to August
- THEN its row shows January, and the tooltip says that it ends in August

#### Scenario: Changing the day of a fixed rule

- WHEN the settings of a fixed rule are saved with the day 12
- THEN it is posted on the 12th from then on
