# Delta for Web Client

## ADDED Requirements

### Requirement: Personal money in the split page

The Split page SHALL have a chart for each person with their personal money in each of the last complete months, all on the same scale from zero, with the values of each point like the charts of the overview. There are no charts until there are two such months.

#### Scenario: Two people

- GIVEN fixed costs in the last three months
- WHEN the split page is opened
- THEN each person has a chart with three points

### Requirement: Estimated incomes

The Split page SHALL say whose income is an estimate, with a link to add payslips. The points of the charts, and the personal money in the overview, SHALL also say so.

#### Scenario: The payslip of this month did not arrive

- GIVEN Ana has a payslip of last month and none of this one
- WHEN the split page is opened
- THEN it says that the income of Ana is an estimate
