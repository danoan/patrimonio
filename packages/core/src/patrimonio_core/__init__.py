"""Patrimônio core: models, schemas and domain logic, independent of any database.

Every service function receives a `Storage` (see `storage.py`). `InMemoryStorage` is the
built-in implementation; persistent ones live in the connectors package.
"""
