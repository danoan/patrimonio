# Tasks

## 1. Core, storage and API

- [ ] 1.1 Tell who created an entry, from the history
- [ ] 1.2 Filter entries by tag, by notes and by whether they are to be resolved, in the three storages
- [ ] 1.3 Compute the totals of entries, in all and by group, with a test per scenario
- [ ] 1.4 Count the use of categories and tags
- [ ] 1.5 Refuse a likely duplicate when asked to
- [ ] 1.6 Offer all of it in the API, and test it

## 2. MCP server

- [ ] 2.1 Add the tools that read, each tested with a real MCP client
- [ ] 2.2 Send the client id of the agent to the API, in the header `X-Agent`, so that the history has it
- [ ] 2.3 Add the tools that change data, those for stocks included, declared as such, with a test per scenario
- [ ] 2.4 Test that no tool gives gross salaries or tax rates

## 3. Web client

- [ ] 3.1 Show which agent created an entry, and test it

## 4. Finish

- [ ] 4.1 Ask Claude Code each question of the household on the example database, and compare the answers
      with the pages
- [ ] 4.2 Update `CLAUDE.md`, `README.md` and the purpose of the agents spec
- [ ] 4.3 Run the checks of `CLAUDE.md`, with `TEST_DATABASE_URL` set
