# Design: groups of categories

## Context

Categories are only a text in entries and rules: there is no table of them.

## Decisions

### Store only what was chosen

A table has the category and its group, for those whose group was chosen. A category used for the
first time needs nothing: it is in expenses. Nothing breaks if a category is no longer used.

Alternative: a table with all the categories, which entries point to. It would allow renaming one
everywhere, but changes every place that writes a category.

### Fixed groups

The groups are `savings`, `expenses` and `leisure` in the code, with their names in the locale files,
like the tiers of accounts.

### Personal money is in leisure

It is what the Split page gives for the dates of that month, so both always agree. Like there, it
comes from the incomes of today, also for past months, and goes down as the rules of the month are
posted. If the expenses are above the income there is none, and it is never negative. Incomes are
in euros, so a pie in dollars does not have it.

### A pie chart with three slices

Three parts of a whole can be read in a pie. Each slice has its name, amount and share written next
to it, so that color is not the only way to tell them apart.
