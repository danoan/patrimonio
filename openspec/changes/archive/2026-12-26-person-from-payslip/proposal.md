# Person from the payslip, and checking it

## Why

A payslip has the name of whose it is, but the user has to choose the person for each one, and can choose the wrong one. The amounts are saved without being seen first, and a scanned one can be misread.

## What Changes

- The person is found by their name in the payslip. What they are called in the settings can be only a part of their full name, such as the first name.
- In the web client, a button opens the window to choose the file. What was read is then shown to be checked and corrected, and is saved only if the user includes it.
- What is not clear is left empty there, instead of refusing the payslip. Agents still get a refusal, and can say whose it is, as with the month.

**Figures that will change:** none.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `household`: whose a payslip is.
- `web-client`: choosing the file, and checking what was read.
- `web-api`: reading and saving apart.
- `agents`: the person can be left out.

## Impact

- `core`: finds the person. The text of the payslip is used for it and not kept.
- `web-api`: a payslip is sent to `/payslips`, with the person as an option. Reading one without saving it, and saving one with the values given, are new.
- `web-client`: the button and the dialog, instead of a row with fields.
- `mcp-server`: the parameter.
