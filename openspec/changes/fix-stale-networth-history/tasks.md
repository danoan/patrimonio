# Tasks

## 1. Compute the history

- [ ] 1.1 Settle the open question of `design.md` with the user, and adjust the delta spec if needed
- [ ] 1.2 Compute `monthly_history` in one pass; replace the tests about saved months by one per
      scenario of the delta spec
- [ ] 1.3 Test that every month agrees with the balances of the accounts at its end
- [ ] 1.4 Measure it again on 10 years of data: about 0.1 to 0.2 s expected

## 2. Remove the saved totals

- [ ] 2.1 Remove the snapshot model and repository from `core` and `connectors`, and from the
      storage contract tests
- [ ] 2.2 Add a migration that drops `networth_snapshot`, and check its downgrade on both databases
- [ ] 2.3 Leave snapshots out of the import from the first version, and test a file that has some
- [ ] 2.4 Remove the mention of the cache from `CLAUDE.md`

## 3. Check

- [ ] 3.1 Run the checks of `CLAUDE.md`, with `TEST_DATABASE_URL` set
- [ ] 3.2 Compare the history before and after on a copy of real data, if the user agrees, and
      explain every difference
