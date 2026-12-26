# Tasks

## 1. Core

- [ ] 1.1 Refuse valuations on accounts that are not `variable`, with a test per type
- [ ] 1.2 Refuse to change the type of an account with valuations, with a test

## 2. Existing data

- [ ] 2.1 Add a migration that turns accounts with valuations into `variable` and logs which ones, and
      test that no balance changes, on SQLite and Postgres
- [ ] 2.2 Do the same in the import from the first version, with a warning per account, and test it

## 3. Web client

- [ ] 3.1 Show the valuation section only for `variable` accounts, with a test per scenario

## 4. Finish

- [ ] 4.1 Update the description of valuations in `CLAUDE.md`
- [ ] 4.2 Run the checks of `CLAUDE.md`, with `TEST_DATABASE_URL` set
- [ ] 4.3 Check the real data for checking accounts with valuations before upgrading it, with the user
