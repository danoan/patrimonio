# Delta for Person from the payslip

## ADDED Requirements

### Requirement: Person of a payslip

The system SHALL find whose a payslip is by the names of the people of the household, of which all the words have to be in it, in any case and with or without accents. If someone is called Monsieur or Madame in it, only those names count. If the user or an agent says who it is, that comes first. If nobody or more than one person is found, it SHALL be asked for.

#### Scenario: Only the first name

- GIVEN a person called "Bruno" in the settings
- WHEN a payslip of "Monsieur Bruno SILVA COSTA" is uploaded
- THEN it is of Bruno

#### Scenario: Somebody else

- GIVEN a household of Alice and Bruno
- WHEN a payslip of "Monsieur Paul SILVA", who lives in "rue Bruno Costa", is uploaded
- THEN nothing is saved until they say who it is

## MODIFIED Requirements

### Requirement: Uncertain payslips are refused

A payslip SHALL NOT be saved as it was read, saying which value is the reason, if one of them is not found, may be more than one, or contradicts the others. The base of the PAS times its rate has to be the amount withheld, and both net amounts have to be between half of the gross and the gross. The user can give the values that are not certain, and an agent only the month and the person.

#### Scenario: A misread digit

- GIVEN a payslip with a base of 3 200,00 € for the PAS and a rate of 10 %, whose amount is read as 820,00 €
- THEN it is refused because of the net taxable income and the PAS rate

#### Scenario: From the 26th to the 25th

- GIVEN a payslip for the period from 26/11/2026 to 25/12/2026
- THEN it is refused until its month is given
