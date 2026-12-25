# Delta for Money

## MODIFIED Requirements

### Requirement: Display formats

The system SHALL show euros as `1 234,56 €`, dollars as `$1,234.56`, reais as `R$ 1.234,56` and percentages as `12,3 %`, in every language.

#### Scenario: A negative amount

- WHEN -123456 euro cents are shown
- THEN the text is `-1 234,56 €`

#### Scenario: A negative amount in reais

- WHEN -123456 cents of real are shown
- THEN the text is `-R$ 1.234,56`
