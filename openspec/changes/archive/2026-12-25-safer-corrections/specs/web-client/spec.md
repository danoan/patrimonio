# Delta for Web Client

## ADDED Requirements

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
