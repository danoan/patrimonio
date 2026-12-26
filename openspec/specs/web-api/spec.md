# Web API Specification

## Purpose

The JSON interface clients use to operate the household's data. Its operations are documented at `/docs`.

## Requirements

### Requirement: Errors

Every error caused by a request SHALL be answered with `{"detail": "<message>"}`: 404 if something does not exist, 422 if the input is invalid or breaks a domain rule.

#### Scenario: Something missing

- WHEN `/accounts/999` is asked for and does not exist
- THEN the answer is 404 with a message

#### Scenario: Several invalid fields

- WHEN a request has more than one invalid field
- THEN `detail` is a single text that covers all of them

### Requirement: Unknown fields are refused

The API MUST refuse input with fields it does not know, so that a misspelled one is not ignored.

#### Scenario: A misspelled field

- WHEN an account is changed with `{"nmae": "Savings"}`
- THEN the answer is 422 and nothing changes

### Requirement: Partial updates

An update SHALL change only the fields sent.

#### Scenario: Only the name

- WHEN an account is changed with only a `name`
- THEN its other fields stay the same

### Requirement: Success means saved

The API MUST answer with success only once the change is committed.

#### Scenario: Saving fails

- GIVEN a change that cannot be committed
- WHEN it is requested
- THEN the answer is an error

### Requirement: Not public

The API has no authentication, so it MUST be reachable only by its clients, never from the internet.

#### Scenario: The Docker deployment

- GIVEN the application deployed with `docker/docker-compose.yml`
- THEN the API is only on the internal network, with no published port and no route in Traefik

### Requirement: Payslips

The API SHALL list the payslips, remove one, and take one in PDF, of up to 10 MB. It answers with the values read, or with the reason why the payslip is refused, and then nothing is saved.

#### Scenario: Not a payslip

- WHEN a PDF without any of the values is sent
- THEN the answer says which ones are missing and nothing changes

### Requirement: Reading and saving a payslip apart

The API SHALL be able to read a payslip in PDF without saving anything, answering with every value that is certain even if others are not, and to save the payslip of a person and month with the values given.

#### Scenario: One value is missing

- WHEN a payslip without the net before PAS is read
- THEN the answer has the other values and says which one is missing, and nothing is saved
