"""The tools that change what exists. The history has what it was before, to undo it."""

import asyncio
from datetime import date
from typing import Annotated, Any, Literal

from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

from patrimonio_core import models
from patrimonio_core.money import parse_cents
from patrimonio_core.schemas import RecurringRuleUpdate, TxnNoteCreate, TxnUpdate
from patrimonio_mcp_server.answers import (
    Accounts,
    AddedNote,
    Amount,
    Entry,
    Rule,
    Tag,
    UpdatedEntry,
    UpdatedRule,
)
from patrimonio_mcp_server.api import ApiClient
from patrimonio_mcp_server.lookup import (
    all_accounts,
    api_for,
    as_in_use,
    find_account,
    words_in_use,
)

_EntryId = Annotated[int, Field(description="As in find_entries")]
_Text = Annotated[str | None, Field(min_length=1, max_length=500)]
_NewAmount = Annotated[Amount | None, Field(description="In units: 1234.56")]
_NewFrom = Annotated[str | None, Field(description="The name or code of the account it leaves")]
_NewTo = Annotated[str | None, Field(description="The name or code of the account it enters")]
_NewCategory = Annotated[
    str | None,
    Field(min_length=1, description="Preferably one in use: see list_categories_and_tags"),
]
_NewTags = Annotated[
    list[Tag] | None,
    Field(description="All the tags it will have, the ones to keep included; []: none"),
]


def _changes(
    accounts: list[models.Account],
    words: models.WordsInUse,
    remarks: list[str],
    clear: list[Any],
    *,
    amount: str | None,
    from_account: str | None,
    to_account: str | None,
    category: str | None,
    tags: list[str] | None,
    **others: object,
) -> dict[str, Any]:
    """By the names of the API, which checks them. Only what changes: to nothing, if in `clear`."""
    active = [account for account in accounts if account.active]
    changes: dict[str, Any] = {name: value for name, value in others.items() if value is not None}
    if amount is not None:
        changes["amount_cents"] = parse_cents(amount)
    if from_account is not None:
        changes["from_account"] = find_account(from_account, active).id
    if to_account is not None:
        changes["to_account"] = find_account(to_account, active).id
    if category is not None:
        changes["category"] = as_in_use("category", category, words.categories, remarks)
    if tags is not None:
        used = [as_in_use("tag", tag, words.tags, remarks) for tag in tags]
        changes["tags"] = ", ".join(dict.fromkeys(used)) or None
    for name in clear:
        field = "comment" if name == "description" else name
        if field in changes:
            raise ToolError(f"Either change or clear {name}, not both")
        changes[field] = None
    if not changes:
        raise ToolError("Nothing to change was given")
    return changes


async def update_entry(
    context: Context,
    entry_id: _EntryId,
    date: Annotated[date | None, Field(description="The day the money moves")] = None,
    amount: _NewAmount = None,
    from_account: _NewFrom = None,
    to_account: _NewTo = None,
    description: _Text = None,
    category: _NewCategory = None,
    tags: _NewTags = None,
    to_resolve: Annotated[
        bool | None, Field(description="Whether to track it until something else happens")
    ] = None,
    clear: Annotated[
        list[Literal["from_account", "to_account", "description", "category"]],
        Field(description="What to leave empty. Without an account, the money is from outside"),
    ] = [],  # noqa: B006 - never changed
) -> UpdatedEntry:
    """Change an entry. Only what is given changes: null leaves it as it is. To write something
    down about an entry, use add_note instead."""
    api = api_for(context)
    txn, accounts, words = await asyncio.gather(
        api.get(models.Txn, f"/transactions/{entry_id}"), all_accounts(api), words_in_use(api)
    )
    remarks: list[str] = []
    changes = _changes(
        accounts,
        words,
        remarks,
        clear,
        amount=amount,
        from_account=from_account,
        to_account=to_account,
        category=category,
        tags=tags,
        date=date.isoformat() if date else None,
        comment=description,
        needs_resolution=to_resolve,
    )
    if txn.recurring_id is not None:
        remarks.append("It was posted from a recurring rule, which stays the same.")
    updated = await api.patch(
        models.Txn, f"/transactions/{entry_id}", TxnUpdate.model_construct(**changes)
    )
    named = Accounts(accounts)
    return UpdatedEntry(
        before=Entry.of(txn, named, words.expense_tag),
        entry=Entry.of(updated, named, words.expense_tag),
        remarks=remarks,
    )


async def _find_rule(rule_id: int, accounts: Accounts, api: ApiClient) -> Rule:
    rule, overview = await asyncio.gather(
        api.get(models.RecurringRule, f"/recurring-rules/{rule_id}"),
        api.get(models.RecurringOverview, "/recurring-rules/overview"),
    )
    return Rule.of(rule, overview, accounts)


async def update_recurring_rule(
    context: Context,
    rule_id: Annotated[int, Field(description="As in list_recurring_rules")],
    description: _Text = None,
    amount: _NewAmount = None,
    day_of_month: Annotated[int | None, Field(ge=1, le=28)] = None,
    from_account: _NewFrom = None,
    to_account: _NewTo = None,
    category: _NewCategory = None,
    tags: _NewTags = None,
    notes: Annotated[
        str | None,
        Field(
            min_length=1,
            max_length=2000,
            description="It replaces the note there is: to add to it, include its text",
        ),
    ] = None,
    clear: Annotated[
        list[Literal["from_account", "to_account", "category", "notes"]],
        Field(description="What to leave empty. Without an account, the money is from outside"),
    ] = [],  # noqa: B006 - never changed
) -> UpdatedRule:
    """Change a recurring rule from the next time it is posted on. Only what is given changes: null
    leaves it as it is. Its type, first and last month and number of installments cannot change.

    For another amount in one month only, use post_recurring_rules instead.
    """
    api = api_for(context)
    accounts, words = await asyncio.gather(all_accounts(api), words_in_use(api))
    named = Accounts(accounts)
    before = await _find_rule(rule_id, named, api)
    remarks = ["Entries already posted stay the same."]
    changes = _changes(
        accounts,
        words,
        remarks,
        clear,
        amount=amount,
        from_account=from_account,
        to_account=to_account,
        category=category,
        tags=tags,
        description=description,
        day_of_month=day_of_month,
        notes=notes,
    )
    if (
        changes.get("from_account", before.from_account) is None
        and changes.get("to_account", before.to_account) is None
    ):
        raise ToolError("A rule needs at least one account")
    await api.patch(
        models.RecurringRule,
        f"/recurring-rules/{rule_id}",
        RecurringRuleUpdate.model_construct(**changes),
    )
    return UpdatedRule(before=before, rule=await _find_rule(rule_id, named, api), remarks=remarks)


async def add_note(
    context: Context,
    entry_id: _EntryId,
    text: Annotated[str, Field(min_length=1, max_length=2000)],
) -> AddedNote:
    """Add a note to an entry, next to those it has: see get_entry. The note of a recurring rule is
    changed with update_recurring_rule."""
    api = api_for(context)
    path = f"/transactions/{entry_id}/notes"
    notes = await api.get(list[models.TxnNote], path)
    if any(note.text == text.strip() for note in notes):
        raise ToolError(f"Entry {entry_id} already has this note")
    note = await api.post(models.TxnNote, path, TxnNoteCreate(text=text))
    return AddedNote(entry_id=entry_id, written_at=note.created_at, text=note.text)
