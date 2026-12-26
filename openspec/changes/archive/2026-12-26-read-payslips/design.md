# Design

## Rules instead of a model

The values are found by their labels, which French payslips mostly share, compared without accents or case:

| Field | Where |
|---|---|
| `gross_cents` | "Salaire brut", "Total brut", "Rémunération brute" |
| `net_before_taxes_cents` | "Net à payer avant impôt sur le revenu" |
| `net_taxable_cents`, `withholding_rate` | the line of the PAS ("prélevé à la source"): its base and its rate |
| `period` | the first and last day of a month, or a month next to "période", "bulletin" or "paie", or the only month written |

Each payroll software has its own layout, so the labels may have to grow.

## What can go wrong

- **Totals of the year.** Amounts with "cumul", "année" or similar in their label or header are left out. If two remain, the payslip is refused.
- **"Montant net social"** is another amount, close to the net before PAS. It is never used.
- **Digits misread by OCR.** In the line of the PAS, base × rate has to be the amount withheld, which makes both certain. "Net imposable" is not looked for: it is often only in a table, whose columns OCR does not keep aligned. Both net amounts have to be between half of the gross and the gross. A misread digit in the gross or in the net before PAS that passes this is not noticed, so the message asks to check the amounts, and the change can be undone.
- **The month is not clear**, as when the period goes from the 26th to the 25th. The user is asked to choose it.

## Text first, OCR if there is none

Text in the PDF is exact, so OCR is used only for files without amounts in their text. It uses the French data of Tesseract, or the English one if that is all there is: accents do not matter, and digits are the same.

## The salary is still in the person

A payslip updates the fields of the person, average included, in the same transaction, instead of computing them when they are read. So nothing else changes, people without payslips keep typing theirs, and undoing an upload in the history restores everything. An older payslip counts only for the average.

## No transaction while reading

OCR takes seconds, so the PDF is read before the transaction is opened. What is wrong with a payslip comes as a code, not as an error, for each client to say it in its words.

## Agents give a path

If an agent sent the file, its content would go through a language model. So the tool takes a path, and the MCP server, which runs in the computer of the user, opens it. Only files that end in `.pdf` are read. The answer has the person and the month: no tool gives gross salaries or tax rates. As an agent does not see the amounts of the payslip it would replace, it cannot replace one.

## Where the code goes

Finding the values is a function from text to values, so it is in `core` and is tested without PDFs. Running programs is in `web-api`. Tests use invented payslips: real ones never enter the repository.
