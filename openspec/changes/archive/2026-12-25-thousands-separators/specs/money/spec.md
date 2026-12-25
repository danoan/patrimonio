# Delta for Money

## MODIFIED Requirements

### Requirement: Typed amounts

The system SHALL accept a comma or a dot as the decimal separator, and SHALL round half a cent up. It SHALL also accept thousands separators (a dot, a comma or a space), when the other separator is used for decimals or they appear more than once. A single comma or dot is the decimal separator. A page MUST NOT change the value of an amount when it formats it.

#### Scenario: Comma or dot

- WHEN `12,34` or `12.34` is typed
- THEN both are read as 1234 cents

#### Scenario: Thousands

- WHEN `1.234,56`, `1,234.56` or `1 234,56` is typed
- THEN all are read as 123456 cents, and the field shows `1234,56`

#### Scenario: Half a cent

- WHEN `0,005` is typed
- THEN it is read as 1 cent

#### Scenario: Not a number

- WHEN `abc`, `1.23,45` or an empty amount is typed
- THEN it is refused and nothing is stored
