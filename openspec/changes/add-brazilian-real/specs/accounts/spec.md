# Delta for Accounts

## MODIFIED Requirements

### Requirement: Account details

An account SHALL have a unique code, a name, a tier (`immediate`, `deferred` or `allocated`: how soon the money can be used), a type (`checking`, `savings` or `variable`), a currency (`EUR`, `USD` or `BRL`), and an opening balance and date.

#### Scenario: Code already used

- GIVEN an account with code `CC`
- WHEN another account is added with code `CC`
- THEN it is refused

#### Scenario: Unknown tier

- WHEN an account is added with tier `Imediato`
- THEN it is refused, and the message lists the valid tiers

#### Scenario: An account in reais

- WHEN an account is added with currency `BRL`
- THEN it is accepted

## ADDED Requirements

### Requirement: One currency per account

The opening balance, the valuations and the movements of an account SHALL all be in the currency of the account. Changing that currency does not convert any amount, and MUST be refused if the account shares a transaction or a recurring rule with an account in a currency other than the new one.

#### Scenario: Correcting the currency

- GIVEN an account added in `EUR` by mistake, with a balance of 100,00 and no transfers
- WHEN its currency is changed to `BRL`
- THEN its balance is `R$ 100,00`

#### Scenario: Transfers with another account

- GIVEN two accounts in `EUR` with a transfer between them
- WHEN the currency of one is changed to `BRL`
- THEN it is refused

### Requirement: Amounts in the currency of the account

Every amount of an account SHALL be shown in the currency of the account, in the web pages and in the CLI.

#### Scenario: Balance in reais

- GIVEN an account in `BRL` with a balance of 1234,56
- WHEN the accounts are listed
- THEN its balance is shown as `R$ 1.234,56`

#### Scenario: A transaction of a dollar account

- GIVEN a transaction of 50,00 from an account in `USD`
- WHEN the transactions are listed
- THEN its amount is shown as `$50.00`
