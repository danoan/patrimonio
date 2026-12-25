# Design: add the Brazilian real

## Context

The templates format amounts with `| eur`, whatever the account. Only the pages about equity in
dollars use `| usd`.

## Decisions

### One format for all languages

Reais are shown as `R$ 1.234,56`, also when the interface is in English, as euros and dollars
already keep one format in every language.

### The currency comes from the account

Decided with the user on 2026-12-25: the values and movements of an account are always in the same
currency. A transaction or a recurring rule has one amount, so it takes the currency of its account,
and its two accounts must share it.

### Changing the currency of an account

It stays possible, to correct a mistake: all its amounts are then read in the new currency, without
being converted. It is refused if the account shares a transaction or a rule with an account in
another currency than the new one, as that would break the rule above.

### Totals are not converted for now

Decided with the user on 2026-12-25: conversion is left for later, and does not hold this change
back. The known gap stays listed in the `net-worth` spec, which then has to mention reais too.

## Risks / Trade-offs

- Transfers between euros and dollars recorded before this change stay as they are. They are to be
  looked for in the real data, and replaced by hand by two transactions each, with the right
  amounts.
