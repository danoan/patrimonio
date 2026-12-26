# Delta for Transactions

## ADDED Requirements

### Requirement: Groups of categories

Every category SHALL belong to one group: `savings`, `expenses` or `leisure`. It is `expenses` unless another one was chosen.

#### Scenario: A new category

- WHEN an entry is recorded with a category never used before
- THEN that category is in `expenses`

#### Scenario: Choosing a group

- GIVEN entries of "Travel" in several months
- WHEN `leisure` is chosen for "Travel"
- THEN all of them count in `leisure`, past ones included
