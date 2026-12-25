# Delta for Web Client

## ADDED Requirements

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

## MODIFIED Requirements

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
