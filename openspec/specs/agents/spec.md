# Agents Specification

## Purpose

How programs such as Claude connect to the household's data, and what they can do with it: the MCP
server they talk to, the tokens that let them in, and the tools. A valid token opens every tool. They
answer questions, record new things, and correct entries and recurring rules, but never delete.

Known gap, not intended behavior: agents can record stock events, but not see which stocks are held.

## Requirements

### Requirement: Adding an agent

An agent SHALL be added with a name. It gets a client id of its own and an access token, which is given only in answer to that request.

#### Scenario: A new agent

- WHEN an agent named "Claude Code" is added
- THEN it has a client id that starts with `claude-code-`, and a token

#### Scenario: Two with the same name

- GIVEN an agent named "Claude Code"
- WHEN another one with that name is added
- THEN their client ids and tokens are different

#### Scenario: No name

- WHEN an agent is added with a blank name
- THEN it is refused

### Requirement: Tokens cannot be read back

The system MUST NOT store a token, only what is needed to recognize it.

#### Scenario: A lost token

- GIVEN an agent whose token was lost
- WHEN the agents are listed
- THEN no token is shown, and the way out is to revoke that agent and add another one

### Requirement: Only known agents

The MCP server MUST refuse, with the status 401, any request without the token of an agent. With one, every tool SHALL be available, whichever agent it is.

#### Scenario: A wrong token

- WHEN a request is made without a token, or with one that is not of any agent
- THEN the answer is 401, and nothing about the household

#### Scenario: Two agents

- GIVEN two agents, each with its token
- WHEN each one lists the tools
- THEN both get the same ones

#### Scenario: The API is down

- GIVEN the web API is not running
- WHEN an agent makes a request
- THEN it is refused with an error, and not let in

### Requirement: Revoking an agent

Revoking an agent SHALL make its token useless from the next request on, without affecting the others.

#### Scenario: One of two

- GIVEN two connected agents
- WHEN one is revoked
- THEN its next request is answered with 401, and the other one still works

### Requirement: Last use

The system SHALL keep when each agent was last recognized, to the minute.

#### Scenario: Never used

- WHEN an agent was added but has not connected yet
- THEN it is shown as never used

### Requirement: Confirming the connection

The MCP server SHALL offer a tool that tells an agent that it is connected, and under which name and client id.

#### Scenario: Asking Claude Code

- GIVEN Claude Code connected with the token of the agent "Claude Code"
- WHEN it uses the tool
- THEN it gets the name "Claude Code" and its client id

### Requirement: Local by default

The MCP server SHALL only accept connections from the computer it runs on, unless configured otherwise, and MUST refuse requests from web pages of other sites.

#### Scenario: A page open in the browser

- GIVEN the MCP server running on this computer
- WHEN a page of another site sends it a request
- THEN it is refused

### Requirement: People

An agent SHALL be able to list the names of the people of the household. No tool SHALL give their gross salary or tax rates.

#### Scenario: Who lives here

- WHEN an agent lists the people
- THEN it gets their names, and no income

### Requirement: Rules

An agent SHALL be able to list the recurring rules by kind, and by whether they are active, finished or pending in a month, the current one by default. Each comes with its accounts, amount, day, notes, status in that month, and whether the money comes in, goes out or moves between accounts. Installments also come with how many are left and what is left to pay.

#### Scenario: Installments left

- GIVEN an active rule of 10 installments of 50,00 €, 4 of them posted
- THEN it comes with 6 installments and 300,00 € left

#### Scenario: Forgotten in an earlier month

- GIVEN a rule that was neither posted nor skipped last month
- WHEN the rules pending last month are listed
- THEN it is among them

### Requirement: Words in use

An agent SHALL be able to list the categories and the tags, each with the number of entries that use it and the date of the last one, and to know which tag marks expenses. The tools take them in any case, and use the one already in use. To look for one that is not in use MUST be refused, with the list of those that are.

#### Scenario: Only in a rule

- GIVEN a rule with the category "Housing", never posted
- THEN "Housing" is listed, with no entries

#### Scenario: Written in another way

- GIVEN entries with the category "Travel"
- WHEN an agent asks for the totals of "travel", or records an entry with it
- THEN "Travel" is used

### Requirement: Totals of entries

An agent SHALL be able to get the totals of the entries between two dates, inclusive, optionally of a category, a tag or an account, and grouped by category, tag, month or account. For each currency they are: the expenses, which are the entries with the expenses tag; the other money that went out; and the other money that came in. Entries between two accounts count only if they have the tag. Entries to resolve are included.

#### Scenario: Expenses in a category

- GIVEN 100,00 € of "Travel" with the expenses tag, and 40,00 € of "Travel" without it, all paid in March
- WHEN the totals of "Travel" in March are asked for
- THEN expenses are 100,00 €, and the other money out is 40,00 €

#### Scenario: Same as the split

- WHEN the totals of a month are asked for
- THEN the expenses are equal to the costs in the Split page for that month

#### Scenario: Savings

- GIVEN a transfer of 200,00 € without the tag, to a savings account
- THEN it is in none of the totals

#### Scenario: Paying back the savings

- GIVEN 300,00 € taken from the savings account without the tag, and 100,00 € put back this month with it
- THEN the expenses of this month include the 100,00 €, and not the 300,00 €

#### Scenario: Rules not posted yet

- GIVEN rules pending in the dates asked for
- THEN the answer says how many, as the totals do not include them

#### Scenario: An expense without accounts

- GIVEN a rule of 18,00 € with the expenses tag and without accounts, posted this month
- THEN the expenses of this month in euros include the 18,00 €

#### Scenario: Neither accounts nor the tag

- GIVEN an entry without accounts nor the expenses tag
- THEN it is in none of the totals

### Requirement: Finding entries

An agent SHALL be able to find entries by a text in their description, category, tags or notes, by dates, category, tag and account, and by whether they are to be resolved. The answer says how many there are in all, and since when each one waits to be resolved.

#### Scenario: A word in a note

- GIVEN an entry with the note "Ask the plumber"
- WHEN "plumber" is searched
- THEN the entry is found

### Requirement: One entry in full

An agent SHALL be able to get everything about an entry: its notes with their dates, the entry or the note that resolved it, the rule it came from, and who created it.

#### Scenario: The notes of an entry

- GIVEN an entry with two notes
- WHEN an agent gets it
- THEN both notes come with their dates, newest first

### Requirement: Contributions

An agent SHALL be able to get the split of the expenses of one month, the current one by default: for each person the net income, whether it is an estimate, the contribution, and what is left as personal money. It SHALL say which rules with the expenses tag are still pending in that month.

#### Scenario: The rent was not posted yet

- GIVEN the rule for the rent has the expenses tag and is pending this month
- WHEN the split is asked for
- THEN the answer names the rent as missing from the expenses

#### Scenario: A month without a payslip

- GIVEN a person without a payslip of the month asked for
- THEN the answer says that their income is an estimate

### Requirement: Balances

An agent SHALL be able to get the balance as of today of one account, by its name or code, or of all active ones. It comes with the balance with later entries, if there are any, and with the month of the valuation, if it comes from one.

#### Scenario: An unknown account

- WHEN the balance of an account that does not exist is asked for
- THEN it is refused, and the message lists the accounts

### Requirement: Recording entries

An agent SHALL be able to record an entry, under the same rules as in the web client. If there is already one with the same date, amount and accounts, it MUST be refused unless the agent states that it is another one.

#### Scenario: The answer was lost

- GIVEN an entry that an agent recorded, without getting the answer
- WHEN it tries to record the same one again
- THEN it is refused, and the message tells which entry is already there

#### Scenario: A new category

- WHEN an entry is recorded with a category that was not in use
- THEN it is accepted, and the answer says that the category is new

### Requirement: Posting rules

An agent SHALL be able to post chosen rules pending in a month, each with another amount for that month if needed. Months after the next one MUST be refused. If one of the rules cannot be posted, none SHALL be.

#### Scenario: Next month

- WHEN an agent posts two rules pending next month
- THEN two entries are created, dated next month

#### Scenario: Two months ahead

- WHEN an agent posts a rule for the month after the next one
- THEN it is refused

### Requirement: Recording stock events

An agent SHALL be able to add a purchase or a sale of a stock in euros, and a vesting or a sale of a US stock, by the ticker and under the same rules as in the web client. An event in dollars MUST come with its exchange rate. If there is already one with the same date, type, stock and quantity, it MUST be refused unless the agent states that it is another one.

#### Scenario: A sale in euros

- GIVEN 10 shares of `FDJ` bought at 20,00 € with 1,00 € of costs
- WHEN an agent records a sale of 4 at 30,00 €, with 1,00 € of costs
- THEN the answer has a realized gain of 38,60 €, and the sale is in the table of euros

#### Scenario: A vesting without a rate

- WHEN an agent records a vesting without the exchange rate
- THEN it is refused, and the message asks for the rate

#### Scenario: A new ticker

- WHEN a purchase is recorded with a ticker that was not in use
- THEN it is accepted, and the answer says that the ticker is new

#### Scenario: The account

- WHEN an agent records a sale
- THEN no entry is created, and the answer says that account balances do not change

### Requirement: Tools that change data

The tools that change data SHALL be declared as such to the agent, and the others as only reading. Those that change what already exists SHALL be declared as destructive. No tool SHALL delete anything.

#### Scenario: Listing the tools

- WHEN an agent lists the tools
- THEN only `create_entry`, `create_recurring_rule`, `post_recurring_rules`, `record_eur_trade`, `record_usd_event`,
  `upload_payslip`, `add_note`, `update_entry` and `update_recurring_rule` are declared as changing data
- AND only the last two are declared as destructive

### Requirement: Uploading a payslip as an agent

An agent SHALL be able to upload a payslip by the path of a PDF in the computer where the MCP server runs, saying whose it is or its month only if the payslip does not. The answer SHALL have the person and the month, and MUST NOT have any amount or rate. If there is already a payslip for that month, it MUST be refused.

#### Scenario: A new payslip

- WHEN an agent uploads `/home/alice/december.pdf`, which is of Alice
- THEN her salary is updated, and the agent only gets her name and the month

#### Scenario: Already there

- GIVEN Alice has a payslip for December
- WHEN an agent uploads another one for that month
- THEN it is refused, and nothing changes

### Requirement: Correcting entries

An agent SHALL be able to change the date, amount, accounts, description, category and tags of an entry, and whether it is to be resolved, under the same rules as in the web client. Only what is given changes. The answer has the entry before and after.

#### Scenario: Only the amount

- WHEN an agent changes the amount of an entry from 100,00 € to 12,50 €
- THEN its other values stay the same, and the answer has both amounts

#### Scenario: Leaving it without a category

- WHEN an agent asks to clear the category of an entry
- THEN the entry has none

#### Scenario: Posted from a rule

- GIVEN an entry posted from a rule
- WHEN an agent changes its amount
- THEN the rule stays the same, and the answer says so

### Requirement: Correcting rules

An agent SHALL be able to change the description, amount, day, accounts, category, tags and note of a recurring rule. Entries already posted stay the same. A rule MUST keep at least one account. The answer has the rule before and after.

#### Scenario: The rent goes up

- GIVEN a rule for the rent of 800,00 €, posted this month
- WHEN an agent changes its amount to 850,00 €
- THEN the entry of this month is still of 800,00 €, and the next one is of 850,00 €

### Requirement: Adding notes

An agent SHALL be able to add a note to an entry. The same note twice in an entry MUST be refused.

#### Scenario: A second note

- GIVEN an entry with a note
- WHEN an agent adds another one
- THEN the entry has both

### Requirement: Creating rules

An agent SHALL be able to create a recurring rule, fixed or in installments, with a description, an amount, a day, a first month, and optionally a category, tags and a note. Installments come with their number, and a fixed rule may have a last month. No entry is created until the rule is posted.

#### Scenario: Paying back the savings

- WHEN an agent creates a rule of 20 installments of 20,00 € to the savings account, from `2027-02` on
- THEN its last month is `2028-09`, and the answer has 20 installments and 400,00 € left

### Requirement: Rules that agents cannot create

A rule created by an agent MUST have at least one account, and a first month that is not before the current one. If there is already an active rule with the same type, description, amount, accounts and first month, it MUST be refused unless the agent states that it is another one.

#### Scenario: The answer to a new rule was lost

- GIVEN a rule that an agent created, without getting the answer
- WHEN it tries to create the same one again
- THEN it is refused, and the message tells which rule is already there

#### Scenario: From a past month

- WHEN an agent creates a rule whose first month is before the current one
- THEN it is refused, and no entry is created
