# Web Client Specification

## Purpose

The web pages of the application, usable in several languages.

## Requirements

### Requirement: Languages

Every text of the interface SHALL be available in Brazilian Portuguese, the default, and English. The choice is made in the sidebar and remembered by the browser.

#### Scenario: First visit

- WHEN the site is opened for the first time
- THEN it is in Brazilian Portuguese

#### Scenario: Switching

- WHEN English is chosen
- THEN the same page is shown in English, and later pages too

### Requirement: Texts live in files

Adding or changing a language MUST NOT need a change to code or templates: only its file, named after the locale.

#### Scenario: A new language

- GIVEN a new `fr.json` with the same keys as `en.json`
- WHEN the web client is restarted
- THEN French is offered in the sidebar

### Requirement: Invalid input

Something typed that cannot be read SHALL be refused with a message in the user's language, and change nothing.

#### Scenario: Text as an amount

- WHEN `abc` is submitted as the amount of a new transaction
- THEN `Valor inválido` is shown and no transaction is created

### Requirement: Editing in place

Values in tables SHALL be editable in place. A refused edit keeps the editor open, with what was typed and an error.

#### Scenario: A bad amount in a cell

- WHEN `abc` is saved in an amount cell
- THEN the cell still shows an editor with `abc` and an error

### Requirement: The API is unavailable

If the API does not answer or fails, the web client SHALL say so in the user's language, not show an empty or partial page.

#### Scenario: The API is stopped

- WHEN a page is opened while the API is down
- THEN the answer is 503 with a message

### Requirement: Access control

The web client has no login of its own, so when deployed it MUST be behind a proxy that authenticates users.

#### Scenario: The Docker deployment

- GIVEN the application deployed with `docker/docker-compose.yml`
- WHEN the site is opened without credentials
- THEN Traefik answers 401
