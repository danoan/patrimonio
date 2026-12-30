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

Values in tables SHALL be editable in place. A refused edit keeps the editor open, with what was typed and an error. Enter SHALL open the cell that has the focus, and the focus SHALL return to it once the value is saved or the edit is cancelled.

#### Scenario: A bad amount in a cell

- WHEN `abc` is saved in an amount cell
- THEN the cell still shows an editor with `abc` and an error

#### Scenario: Only with the keyboard

- GIVEN a cell reached with Tab
- WHEN Enter is pressed, a value is typed, and Enter is pressed again
- THEN the value is saved, and the cell has the focus

#### Scenario: Changing one's mind in a list

- GIVEN the account of an entry was opened with Enter, and another one reached with the arrows
- WHEN Escape is pressed
- THEN nothing is saved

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

### Requirement: Settings in tabs

The Settings page SHALL be divided into seven tabs: taxes, split, projection, categories, household, agents and history. Each one SHALL have its own address.

#### Scenario: Opening the settings

- WHEN the Settings page is opened from the sidebar
- THEN the tab of taxes is shown, and the settings of the others are hidden

#### Scenario: Reloading

- GIVEN the tab of the split is open
- WHEN the page is reloaded
- THEN the same tab is shown

#### Scenario: No people yet

- GIVEN a household without people
- WHEN the link to set them up is followed from the split page
- THEN the Settings page opens on the tab of the household

### Requirement: Settings show their saved value

The field of a setting SHALL show the value that is saved, without repeating it elsewhere.

#### Scenario: The rate is saved

- WHEN `0.28` is saved as the PFU rate
- THEN the field shows `0.28`

### Requirement: Choosing the fixed expenses tag

The fixed expenses tag SHALL be typed in a field that suggests the existing tags closest to the text, ignoring accents, missing letters and small typos. Pressing Enter saves the text typed, creating the tag if it does not exist. A suggestion can also be chosen, with the mouse or the arrow keys.

#### Scenario: A few letters

- GIVEN the tags `casa` and `fixo`
- WHEN `cas` is typed
- THEN `casa` is suggested, and `fixo` is not

#### Scenario: A new tag

- GIVEN no tag `viagem`
- WHEN `viagem` is typed, followed by Enter
- THEN `viagem` is the fixed expenses tag, and is suggested from then on

#### Scenario: An existing tag in capital letters

- GIVEN the tag `casa`
- WHEN `CASA` is typed, followed by Enter
- THEN `casa` is the fixed expenses tag, and no other tag is created

#### Scenario: Nothing typed

- WHEN the field is emptied, followed by Enter
- THEN there is no fixed expenses tag

#### Scenario: More than one tag

- WHEN `casa, fixo` is typed, followed by Enter
- THEN it is refused with a message in the user's language

### Requirement: Adding people in the table

People SHALL be added in the last row of their table, with one input under each column that can be filled in.

#### Scenario: A new person

- GIVEN the last row was clicked, anywhere along it, and every input was filled in
- WHEN Enter is pressed
- THEN the person is in the table, and the last row has the button again

#### Scenario: Changing one's mind

- GIVEN some inputs were filled in
- WHEN Escape is pressed
- THEN nobody is added, and the inputs are empty the next time

#### Scenario: An amount that cannot be read

- WHEN the row is saved with `abc` as an amount
- THEN a message is shown, nobody is added, and the row keeps what was typed

### Requirement: Explained columns of people

Every column of the table of people, other than the name, SHALL have a tooltip that says what the amount is and what it is used for.

#### Scenario: Why the net salary cannot be edited

- WHEN the pointer is over the "Net Salary" column header
- THEN a tooltip says that it is calculated, as net before PAS minus PAS

### Requirement: Notifications

A message that needs no answer from the user SHALL be shown in a panel at the bottom right of the page, which disappears by itself. A new message replaces the one shown.

#### Scenario: Something was saved

- WHEN the amount of a transaction is changed
- THEN "Saved" appears in the panel, and disappears after a few seconds

#### Scenario: Something was removed

- WHEN a transaction is removed
- THEN "Removed" appears in the panel

#### Scenario: An error, then a success

- GIVEN the panel shows that a value is invalid
- WHEN the value is corrected and saved
- THEN the panel shows "Saved" instead

### Requirement: Messages that need the user

A question, or an error next to an input that is still open, SHALL stay where it is until the user deals with it, and MUST NOT be shown as saved.

#### Scenario: A bad amount in a cell

- WHEN `abc` is saved in an amount cell
- THEN the error stays in the cell, and "Saved" does not appear

### Requirement: One button saves the settings

The Settings page SHALL have a single button that saves the changes made in all its tabs, and only those. It SHALL be faded and disabled while there is nothing to save. The table of people is not included: it saves each cell when it is edited.

#### Scenario: Something changes, and changes back

- GIVEN a saved PFU rate of `0.30`
- WHEN `0.31` is typed, then `0.30` again
- THEN the button is enabled, then faded again

#### Scenario: Changes in two tabs

- GIVEN a new PFU rate was typed, and then a new fixed expenses tag, in another tab
- WHEN the button is used
- THEN both are saved, and the button is faded

#### Scenario: Two people at once

- GIVEN two open Settings pages, and a PFU rate saved from the first
- WHEN only the tag is changed and saved from the second
- THEN the PFU rate saved from the first is kept

#### Scenario: One of the values is refused

- GIVEN a new tag was typed, and `7` as the PFU rate
- WHEN the button is used
- THEN a message says what is wrong with the PFU rate, and neither is saved

### Requirement: Adding US stock events in the table

Vestings and sales in dollars SHALL be added in the last row of their table, in the same way as people. The withholding and the net amount in euros are calculated, so they have no input.

#### Scenario: A new sale

- GIVEN the last row was clicked, and a sale of 1 000,00 US$ gross and 600,00 US$ net was typed, at a rate of `0.92`
- WHEN Enter is pressed
- THEN the sale is in the table, with 400,00 US$ withheld and 552,00 € net, and the totals above include it

#### Scenario: Which rate to type

- WHEN the pointer is over the input of the rate
- THEN a tooltip says that it is in euros per dollar

### Requirement: Tax brackets in the settings

The income tax brackets SHALL be shown in the tab of taxes of the Settings page, with a button that restores those of 2024. The tax page SHALL link to them instead of showing them.

#### Scenario: From the tax page

- WHEN the link to the brackets is followed from the tax page
- THEN the Settings page opens on the tab of taxes, which shows them

#### Scenario: Back to the values of 2024

- GIVEN brackets that were changed through the API
- WHEN the button that restores them is used
- THEN the table shows the brackets of 2024, and changes not yet saved in the other settings are kept

### Requirement: Stocks in one page

The Stocks page SHALL have a tab for euros, shown first, and one for dollars, each with its own address. Amounts in the two currencies are not added up.

#### Scenario: The former address

- WHEN `/stocks-usd` is opened
- THEN the Stocks page opens on the tab of dollars

### Requirement: Trades in the table

The tab of euros SHALL show the open positions and, below them, the trades of every stock, the newest first. Trades SHALL be added in the last row of their table, in the same way as people. The realized gain is calculated, so it has no input.

#### Scenario: A sale

- GIVEN 10 shares bought at 20,00 € with 1,00 € of costs
- WHEN a sale of 4 shares at 30,00 €, with 1,00 € of costs, is added in the last row
- THEN the position shows 6 shares, and the sale is in the table with 38,60 € realized

#### Scenario: Selling more than what is held

- GIVEN 6 shares held
- WHEN a sale of 7 is added
- THEN a message says that it is not possible, and the row keeps what was typed

### Requirement: The same columns for stocks

The tables of trades and of events in dollars SHALL start with the same columns, in the same order: date, type, ticker, quantity, price, gross, costs or tax withheld, net, and realized gain. The table in dollars SHALL add the exchange rate and the net amount in euros.

#### Scenario: A purchase

- GIVEN a purchase of 10 shares at 20,00 €, with 1,00 € of costs
- THEN its gross amount is 200,00 € and its net amount, what was paid, is 201,00 €

#### Scenario: A sale

- GIVEN a sale of 4 shares at 30,00 €, with 1,00 € of costs
- THEN its gross amount is 120,00 € and its net amount, what was received, is 119,00 €

### Requirement: Typing a ticker

The ticker of a new entry SHALL be typed, with the existing ones of that currency suggested. A new ticker SHALL be created with the entry, and only if the entry is accepted.

#### Scenario: The first purchase

- GIVEN no tickers
- WHEN a purchase of `FDJ` is added
- THEN the ticker is created, and is suggested from then on

#### Scenario: A ticker in the other currency

- GIVEN `SOUN` in dollars
- WHEN a purchase of `SOUN` is added in the tab of euros
- THEN it is refused, with a message that says why

### Requirement: Expenses by category in the overview

The overview SHALL show the expenses of a month for each category, from the largest to the smallest, with a bar, the amount and the share of the total, and their total. Expenses are the entries with the expenses tag, as in the Split page. The current month is shown first, and the previous and next ones can be chosen without reloading the page. Currencies are never added to each other.

#### Scenario: A month with expenses

- GIVEN 300,00 € of "Home" and 100,00 € of "Food" with the expenses tag this month, and 50,00 € of "Food" without it
- WHEN the overview is opened
- THEN "Home" comes first with 300,00 € and 75 %, then "Food" with 100,00 € and 25 %, and the total is 400,00 €

#### Scenario: Another month

- WHEN the previous month is chosen
- THEN its expenses are shown, and the rest of the page does not change

#### Scenario: The entries of a category

- WHEN "Food" is clicked
- THEN the Transactions page opens with the entries of "Food" in that month

#### Scenario: Rules not posted yet

- GIVEN a rule with the expenses tag that is pending in the month shown
- THEN a note says that the total does not include it

#### Scenario: No tag for expenses

- GIVEN no expenses tag in the settings
- THEN the overview says so, with a link to choose it

### Requirement: Expenses by group in the overview

The overview SHALL show the expenses of the month chosen for the expenses by category in a pie chart with the three groups of categories, each with its name, amount and share. Entries without a category are in the group of expenses. Leisure includes the personal money of each person in that month, as in the Split page, and tells how much it is.

#### Scenario: A month with the three groups

- GIVEN expenses of 100,00 € in savings, 300,00 € in expenses and 100,00 € in leisure
- AND nobody in the household has an income
- THEN the pie shows them with 20 %, 60 % and 20 %

#### Scenario: Personal money

- GIVEN incomes of 1 000,00 €, and expenses of 600,00 € in the group of expenses
- THEN leisure has 400,00 €, or 40 %, and says that they are personal
- AND the bars and their total have only the 600,00 €

#### Scenario: Expenses above the income

- GIVEN incomes of 500,00 €, and expenses of 600,00 €
- THEN there is no personal money in leisure

#### Scenario: Another month

- WHEN the previous month is chosen
- THEN the pie and the bars both show it

### Requirement: Choosing the group of a category

The settings SHALL have a tab with all the categories in use, each with its group, which can be changed.

#### Scenario: Moving a category

- WHEN leisure is chosen for "Travel"
- THEN it is saved, and the pie chart counts "Travel" in leisure

### Requirement: Values in the charts of the overview

The charts of the monthly evolution and of the projection SHALL tell the month and the amount of the point closest to the mouse, or to the finger. With the keyboard, the arrows go from one point to the next.

#### Scenario: With the mouse

- WHEN the mouse is over a month of a chart
- THEN that point is marked, with its month and amount next to it, until the mouse leaves the chart

#### Scenario: With the keyboard

- GIVEN the focus is in a chart
- WHEN the left arrow is pressed twice
- THEN the month and the amount before the last ones are shown

### Requirement: Projection in the overview

The overview SHALL end with the projection of the next 24 months, or of 12 or 36 if the user chooses so: the expected total of each tier in the last month, the range of the grand total, a chart with the cautious, expected and optimistic total of each month, and what the change is made of.

#### Scenario: Another number of months

- WHEN 12 months are chosen
- THEN the projection shows 12 months, and the rest of the page does not change

#### Scenario: The former address

- WHEN `/projection` is opened
- THEN the overview opens at the projection

#### Scenario: A point of the chart

- WHEN the mouse is over a month of the projection
- THEN its expected total is shown, with the cautious and the optimistic ones

### Requirement: Cards of the stocks in euros

The tab of euros SHALL start with a card for each of its totals, in the same style as the tab of dollars.

#### Scenario: Entering a price

- GIVEN a stock without a price, so that two cards show "—" and its ticker
- WHEN its price is entered in the table of positions
- THEN the cards show the value and the gain, without reloading the page

### Requirement: Accounts in tabs

The Accounts page SHALL have one tab for each account type, each with its own address, with checking accounts shown first. The opening date and balance SHALL be shown, and be editable like the other details.

#### Scenario: Changing the type

- GIVEN a checking account
- WHEN its type is changed to savings
- THEN it is in the tab of savings, and the tab of checking accounts stays open

#### Scenario: Correcting the opening balance

- GIVEN an account without transactions, opened with 100,00 €
- WHEN its opening balance is changed to 150,00 € in the table
- THEN its balance is 150,00 €

### Requirement: Adding accounts in the table

Accounts SHALL be added in the last row of the table of a tab, in the same way as people, and get the type of that tab. The balance is calculated, so it has no input.

#### Scenario: A new savings account

- GIVEN the tab of savings is open
- WHEN an account is added in the last row
- THEN it is a savings account, and the same tab stays open

#### Scenario: A code already used

- WHEN the row is saved with the code of another account
- THEN a message is shown, no account is added, and the row keeps what was typed

### Requirement: Described account types

Each tab of the Accounts page SHALL describe its account type above the table: what it is for, where the balance comes from, and whether it counts toward the net worth.

#### Scenario: Checking accounts

- WHEN the tab of checking accounts is open
- THEN the text above the table says that they are left out of the net worth

### Requirement: Transactions in one page

The Transactions page SHALL have a tab for the entries, shown first, and one for the recurring rules, each with its own address. While rules are pending for the current month, a notice above the tabs SHALL say how many and offer to apply them.

#### Scenario: Applying the rules from the entries

- GIVEN the tab of entries is open, and a rule is pending
- WHEN the rules are applied from the notice
- THEN the new entry is in the table, without reloading the page, and the notice is gone

#### Scenario: The former address

- WHEN `/recurring` is opened
- THEN the Transactions page opens on the tab of recurring rules

### Requirement: Adding entries in the table

Entries SHALL be added in the first row of their table, which is otherwise used in the same way as the last row of the table of people. The date SHALL be the current day until another is chosen. The dates chosen in the filter SHALL still apply afterwards.

#### Scenario: A new entry

- GIVEN the first row was clicked, and a date, an account and an amount were filled in
- WHEN Enter is pressed
- THEN the entry is in the table, and the first row has the button again

#### Scenario: Without choosing a date

- GIVEN it is 2026-03-10, and only an account and an amount were filled in
- WHEN Enter is pressed
- THEN the entry is dated 2026-03-10

### Requirement: Entries to resolve

Entries tracked and not yet resolved SHALL be listed in a table of their own, named "To resolve", above the others. It SHALL be shown only while there are any.

#### Scenario: The last one is resolved

- GIVEN a single entry to resolve
- WHEN it is resolved
- THEN it is among the other entries, and the table "To resolve" is gone

### Requirement: Entries by month

The entries SHALL be limited with one click to those of last month, of the current month or of next month, whole months in all cases, or to custom dates typed in a dialog, of which either can be left empty. The choice in use SHALL be highlighted. The current month SHALL be used when the page is opened, and one more click SHALL show the entries of all dates. Entries to resolve are always all shown.

#### Scenario: Last month

- GIVEN it is March 2026
- WHEN "Last month" is chosen
- THEN the entries from 2026-02-01 to 2026-02-28 are shown

#### Scenario: Rules posted ahead

- GIVEN it is March 2026, and the rules of April are posted
- WHEN "Next month" is chosen
- THEN their entries are shown

#### Scenario: Custom dates

- WHEN "Custom" is chosen, and only 2026-01-01 is entered, as the first date
- THEN the entries since then are shown, and the button shows the date

#### Scenario: Nothing in the dates

- GIVEN there are entries, but none this month
- WHEN "Current month" is chosen
- THEN the table says that there are no entries in these dates

### Requirement: Grouping entries by account

The entries SHALL be shown in a list, or grouped by account. Each group has the number of entries, the money that came in, the money that went out and the difference, and opens to show its entries. All the entries in the dates and filters chosen count, those to resolve included. The choice SHALL stay when other dates or filters are chosen, and when the page is reloaded. The list is where entries are added and changed.

#### Scenario: Last month by account

- GIVEN the entries are grouped by account
- WHEN "Last month" is chosen
- THEN they are still grouped, with the totals of last month

#### Scenario: More than what the list shows

- GIVEN an account with 30 entries of 1,00 € this month, of which the list shows 5
- WHEN they are grouped by account
- THEN the group says 30 entries and 30,00 €

#### Scenario: Only an account

- GIVEN a transfer from A to B
- WHEN the entries are grouped, and the account A is chosen
- THEN there is only the group of A

### Requirement: Split by month

The period of the split SHALL be chosen in the same way as that of the entries: last month, current month, next month or custom dates, of which both are needed. The current month SHALL be used when the page is opened, so there is always a choice in use.

#### Scenario: Last month

- GIVEN it is March 2026
- WHEN "Last month" is chosen
- THEN the fixed costs are those from 2026-02-01 to 2026-02-28

#### Scenario: Next month

- GIVEN it is March 2026, and the rules of April are posted
- WHEN "Next month" is chosen
- THEN the fixed costs are those from 2026-04-01 to 2026-04-30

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

### Requirement: Same names in the split

The amounts of a person shown in both the split and the table of people SHALL have the same names and tooltips.

#### Scenario: In English

- WHEN the split page is opened in English
- THEN its table has the columns "Gross Salary", "Net before PAS", "PAS" and "Net Salary"

### Requirement: Active and finished rules

The recurring rules SHALL be divided into two tabs: active, shown first, and finished. The one open SHALL stay open when a rule is changed. Each one SHALL be filtered by the categories of its own rules, and say so when it has none.

#### Scenario: Editing a finished rule

- GIVEN the tab of finished rules is open
- WHEN the category of one of them is changed
- THEN the same tab is still open

#### Scenario: Filtering the active rules

- GIVEN the active rules are limited to a category
- WHEN the tab of finished rules is opened
- THEN all the finished rules are shown

### Requirement: Fixed rules and installments apart

Active and finished rules SHALL each be divided into fixed ones, shown first, and installments, shown one kind at a time. Each kind SHALL be filtered by the categories of its own rules, and say so when there is no rule.

#### Scenario: Looking at the installments

- GIVEN the active fixed rules are shown
- WHEN "Installments" is chosen
- THEN the active installments are shown instead

### Requirement: Few rules at first

A table of rules SHALL show 5 of those that match its filter, the ones pending this month first. If there are more, its last row SHALL say how many, and show up to 20 when clicked, then 20 more each time. When all are shown, it SHALL go back to 5. What is shown SHALL stay the same when a rule is changed.

#### Scenario: Eighteen rules

- GIVEN 18 active fixed rules
- WHEN the last row, "Show more (13)", is clicked
- THEN the 18 are shown, and the last row is "Show less"

#### Scenario: More than twenty

- GIVEN 45 active fixed rules, of which 5 are shown
- WHEN the last row is clicked twice
- THEN 40 are shown, and the last row says that 5 are left

#### Scenario: Five or fewer

- GIVEN 5 active fixed rules
- THEN all are shown, without that row

### Requirement: Columns of the recurring rules

The tables of fixed rules SHALL show their first month, and neither their day, period nor progress; the finished ones SHALL also show their last month. Those of installments SHALL show the day, the period and how many are left. The day of any rule SHALL be changed in its settings. All of them SHALL show the names of the accounts, and whether the rule is pending, was posted or was skipped in the current month, starts later, or is finished.

#### Scenario: A fixed rule with an end

- GIVEN an active fixed rule from January to August
- THEN its row shows January, and the tooltip says that it ends in August

#### Scenario: Changing the day of a fixed rule

- WHEN the settings of a fixed rule are saved with the day 12
- THEN it is posted on the 12th from then on

#### Scenario: A rule that was skipped

- WHEN a rule is skipped this month
- THEN its status is "Skipped"

### Requirement: Button to finish a fixed rule

Each active fixed rule that has started SHALL have a button to finish it, after a confirmation. If the rule is pending for the current month, the confirmation SHALL say that it will not be posted.

#### Scenario: The gym membership ends

- WHEN the button of an active fixed rule is clicked and confirmed
- THEN it moves to the finished rules, with the current month as its end

### Requirement: Few entries at first

The tables of entries and of entries to resolve SHALL show 5 rows, the latest entries first. If there are more, the last row SHALL say how many, and show up to 20 when clicked, then 20 more each time. When all are shown, it SHALL go back to 5. As many SHALL be shown after one is changed or removed, and 5 again when other dates are chosen.

#### Scenario: Entries of a month

- GIVEN last month has 45 entries, of which 5 are shown
- WHEN the last row, "Show more (40)", is clicked
- THEN 20 are shown, all of last month, and the last row says that 25 are left

#### Scenario: Adding an older entry

- GIVEN 5 entries are shown, and 30 are more recent than the 14th
- WHEN an entry is added for the 14th
- THEN 40 are shown, the new one included

### Requirement: Form of a recurring rule

A recurring rule SHALL be added in a dialog with three tabs: payment (type, description, amount and accounts), schedule (day, first month, and last month or number of installments) and details (category, tags and note). Each field SHALL have a description. The last month SHALL be asked for fixed rules only, and the number of installments, which is required, for installments only. The first month SHALL be the current one at first.

#### Scenario: Only the payment

- GIVEN the description and the amount of a fixed rule are filled in
- WHEN "Create rule" is clicked in the first tab
- THEN the rule is created, starting in the current month on the 1st

#### Scenario: A required field in another tab

- GIVEN the type is installments, and their number is empty
- WHEN "Create rule" is clicked in the first tab
- THEN no rule is created, and the schedule is open on that field

#### Scenario: Another rule

- GIVEN a rule was just created
- WHEN the dialog is opened again
- THEN its fields are as at first, in the first tab

### Requirement: Deleting a rule

Deleting a recurring rule SHALL ask once what to do, with a button for each choice: delete the rule only, delete it with the entries it created, or cancel. Nothing SHALL be deleted by cancelling.

#### Scenario: Changing one's mind

- GIVEN the dialog to delete a rule is open
- WHEN "Cancel" is clicked
- THEN the rule and its entries are still there

#### Scenario: The rule only

- WHEN "Remove the rule only" is clicked
- THEN the rule is gone, and its entries are still in the table of entries

### Requirement: Correcting the accounts of an entry

The accounts of an entry SHALL be editable in the table of entries, like its other values. Leaving an entry without any account SHALL be refused, saying why.

#### Scenario: The wrong account

- GIVEN an entry paid from the joint account by mistake
- WHEN its account is changed to that of Alice
- THEN the balance of both accounts is right

### Requirement: Choosing the rules to post

The dialog to post recurring rules SHALL list those pending in a month, in order of their day, all ticked, with an amount that can be changed. It SHALL open on the first month offered that has any, and show the totals and the number of the ticked ones. Nothing SHALL be posted before its button is clicked.

#### Scenario: All but one

- GIVEN 19 rules are pending in January
- WHEN January is chosen, one rule is unticked and "Post (18)" is clicked
- THEN 18 entries are created, and one rule is still pending in January

#### Scenario: None ticked

- WHEN no rule is ticked
- THEN the button cannot be clicked

### Requirement: Finding entries

The entries SHALL be limited, while typing, to those with a text in their description, category, tags or notes, and to a category and an account chosen from lists, together with the dates. These choices SHALL stay after an entry is added, changed or removed, and when other dates are chosen. Adding an entry that they leave out SHALL be notified as such.

#### Scenario: Spent on groceries last month

- GIVEN "Last month" is chosen
- WHEN the category "Groceries" is chosen
- THEN only the groceries of last month are shown

#### Scenario: An entry of another month

- GIVEN the current month is shown
- WHEN an entry of the month before is added
- THEN the notification says that it was saved, but is not among those shown

### Requirement: Direction of the money

The amount of an entry SHALL have a plus sign if it comes from outside, a minus sign if it goes outside, each with its color, and neither if it moves between two accounts.

#### Scenario: A salary and a transfer

- GIVEN a salary, and a transfer to the savings account
- THEN the salary has a plus sign, and the transfer has no sign

### Requirement: Suggested categories and tags

The fields for a category or for tags in the pages of transactions and of an account SHALL offer the ones in use while typing. New ones can still be typed.

#### Scenario: A second tag

- GIVEN "home, " was typed as tags
- THEN each other tag is offered after "home"

### Requirement: Icons of a row

The buttons with an icon in a row of entries or rules SHALL be shown when the row is pointed at or has the focus, and always when they are in use, as with a flag or a note. Where there is no pointer, they SHALL always be shown.

#### Scenario: An entry with a note

- GIVEN an entry with a note, not pointed at
- THEN the button for notes is shown, and those to track and to remove it are not

### Requirement: Small screens

No page SHALL be wider than the screen of a phone; a wide table scrolls by itself. The entries SHALL be shown there as cards, with every value still editable.

#### Scenario: Entries on a phone

- GIVEN a screen 390 pixels wide
- THEN each entry shows its description, amount, date, category and accounts without scrolling sideways

### Requirement: Agents in the settings

The tab of agents SHALL list them with their name, client id, and when they were added and last used. One is added in the last row of the table, by its name, and revoked with a button that asks for confirmation. Both take effect at once, without the button that saves the settings.

#### Scenario: Adding Claude Code

- WHEN "Claude Code" is typed in the last row, followed by Enter
- THEN a dialog shows its token, the address of the MCP server and the command that connects Claude Code, each with a button to copy it
- AND it says that the token will not be shown again

#### Scenario: The dialog was closed

- WHEN the dialog is closed and the page is loaded again
- THEN the agent is in the table, and its token is nowhere in the page

#### Scenario: Revoking

- WHEN the button to revoke an agent is clicked and confirmed
- THEN it leaves the table

### Requirement: Later entries in the page of an account

The page of an account SHALL show its balance as of today and, only if there are entries dated later, the balance with them. In the statement, those entries SHALL look different from the others.

#### Scenario: Nothing ahead

- GIVEN an account whose entries are all dated up to today
- THEN a single balance is shown

### Requirement: History in the settings

The tab of the history SHALL list the changes, the newest first, in pages, each with its date and time, who made it, a sentence that says what it did, and a button to undo it, which asks for confirmation. A change opens to show the values before and after. The list can be limited to the changes of the web client, the CLI or one agent. Undoing takes effect at once, without the button that saves the settings.

#### Scenario: Undoing

- GIVEN a deleted entry
- WHEN its change is undone and confirmed
- THEN a message says so, the change is shown as undone, and the undoing is at the top of the list

#### Scenario: A later change depends on it

- WHEN a change that cannot be undone yet is undone
- THEN a message names the later change, and nothing else happens

#### Scenario: What an agent did

- WHEN the list is limited to "Claude Code"
- THEN only its changes are shown

### Requirement: Entries created by an agent

An entry created by an agent SHALL show it, with the name of the agent, among the entries and in the statement of its accounts.

#### Scenario: Recorded by Claude Code

- GIVEN an entry created by the agent "Claude Code", and another one typed in the page
- THEN only the first one has a mark, that tells "Claude Code"

### Requirement: Table of payslips

The tab of the household SHALL have, below the table of people, one with the payslips, the newest month first: their month, person, amounts, PAS rate and when they were uploaded. One is added with the button in the last row, and removed with a button that asks for confirmation. Both update the table of people at once.

#### Scenario: A new payslip

- WHEN the payslip of Alice for December is included
- THEN it is in the table, and the table of people has its amounts and its PAS rate for Alice
- AND it is one change in the history, which can be undone

#### Scenario: The average

- GIVEN Alice has three payslips in the last 12 months
- THEN her average net taxable income says that it is of 3 out of 12, and cannot be edited

#### Scenario: Something else

- WHEN a file that is not a PDF is chosen
- THEN a message says so and nothing changes

### Requirement: Checking a payslip

The button to upload a payslip SHALL open the window to choose the file. Once read, a dialog SHALL show its person, month, amounts and PAS rate, all of which can be changed. What is not clear in the payslip is empty, and has to be filled in. Nothing SHALL be saved until the user includes it. If there is already a payslip of that person and month, the dialog SHALL say that it will be replaced before doing so.

#### Scenario: Correcting a value

- GIVEN the dialog with a gross of 3 900,00 €
- WHEN the user changes it to 4 000,00 € and includes the payslip
- THEN it is saved with 4 000,00 €

#### Scenario: Cancelling

- WHEN the user closes the dialog without including the payslip
- THEN nothing changes

#### Scenario: Another payslip of the month

- GIVEN Alice has a payslip for December
- WHEN another one is included for that month
- THEN the user is told that it takes the place of the first, and it is saved only if they confirm

### Requirement: Explained projection

The projection SHALL have a help button that opens an explanation of how it is computed, in the user's language: where it starts, what each month adds, what the range means and what it cannot know. It SHALL say which months were averaged, how much came in and went out per month, and which tag leaves entries out.

#### Scenario: Opening the help

- GIVEN irregular money in the last 6 complete months
- WHEN the help button is pressed
- THEN a dialog tells the first and the last of these months, and the two averages

#### Scenario: Nothing to average

- GIVEN no entries in past months
- WHEN the help button is pressed
- THEN the dialog says that there are no past months to average yet

### Requirement: Expected return in the page of an account

The page of an account SHALL show its expected yearly return, and let it be changed, except for checking accounts, which the projection leaves out.

#### Scenario: Setting it

- WHEN `3,5` is saved as the expected return of an account
- THEN the field shows `3,50`, and the projection of the overview uses it

#### Scenario: Not a rate

- WHEN `abc` is saved
- THEN it is refused with a message next to the field, and the return stays the same

### Requirement: Choosing the tag of exceptional entries

The tag of the entries that the projection leaves out SHALL be chosen in the settings, in the same way as the fixed expenses tag. It may be empty.

#### Scenario: Choosing it

- GIVEN the tag `one-off`
- WHEN `one` is typed in the field, and the suggestion is chosen and saved
- THEN the average of the irregular money no longer counts the entries with that tag
