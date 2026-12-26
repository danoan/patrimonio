# Read payslips

## Why

The salaries in the settings change with every payslip, and are copied by hand: several values per person, easy to confuse with others next to them. Their average over 12 months has to be calculated apart. A payslip is private, so it must not be sent to anyone to be read.

## What Changes

- The tab of the household has a table of payslips, below the one of people. A payslip is uploaded in PDF in its last row, for one person.
- It is read, and its month, gross, net before PAS, net taxable income and PAS rate are kept. The file is not.
- The salary and the PAS rate of a person are those of their latest payslip. Their average net taxable income is computed from their payslips of the last 12 months, and is no longer typed once there is one.
- PDFs with text are read directly. Scanned ones go through OCR (Tesseract). Both happen in the server of the application, without other services or language models.
- A value that is missing, or that is not certain, is refused instead of guessed, saying which one.
- Agents can upload a payslip by the path of its file. They get neither its content nor its amounts.
- The script that reads a file can be run from a terminal. It shows the values and saves nothing.

Out of scope: keeping the PDFs, editing a payslip (it can be removed, or uploaded again), and payslips of other countries.

**Figures that will change:** none until a payslip is uploaded. Then the split and the income tax estimate follow, as when the values are typed. With few payslips, the average is only of those.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `household`: payslips, and what follows from them.
- `web-api`: uploading, listing and removing payslips.
- `web-client`: the table of payslips.
- `agents`: the tool to upload one.

## Impact

- `core`: finds the values in the text of a payslip, and keeps them. No new dependency.
- `connectors`: a table, and its migration (`0005`).
- `web-api`: gets the text out of the PDF with `pdftotext`, `pdftoppm` and `tesseract`, programs of the system. They are added to the Docker image.
- `web-client`, `mcp-server`: the table, the tool, and their messages.
- `cli`: the example database has payslips.
