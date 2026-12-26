"""Puts the changes of the history into words."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from patrimonio_core.models import Change, ChangedRow, HistoryEntry, UndoBlocker
from patrimonio_core.money import fmt_eur, fmt_pct, fmt_usd
from patrimonio_core.recording import RECORDED
from patrimonio_web_client.i18n import translate

type _Row = Mapping[str, Any]

# What a change is about: the first of these in it. The others follow from it, such as the notes
# of a removed entry.
_SUBJECTS = (
    "agents",
    "recurring_rules",
    "recurring_events",
    "txns",
    "txn_notes",
    "accounts",
    "valuations",
    "trades",
    "usd_events",
    "instruments",
    "prices",
    "payslips",
    "people",
    "tax_brackets",
    "settings",
    "category_groups",
    "expected_yields",
)
# Of no use to the user.
HIDDEN_FIELDS = {"id", "created_at", "last_used_at", "sort_order", "source_year", "is_opening"}
_KINDS = {"recurring_rules": "recurring_kind", "trades": "trade_kind", "usd_events": "usd_kind"}
_FEW_NAMES = 3
_LONG = 60


@dataclass(frozen=True)
class ChangedField:
    label: str
    before: str
    after: str


@dataclass(frozen=True)
class RowDetails:
    title: str
    fields: list[ChangedField]


def _format(entity: str, name: str, value: Any, entry: HistoryEntry, locale: str) -> str:
    if value is None or value == "":
        return "—"
    if isinstance(value, bool):
        return translate(locale, "history.yes" if value else "history.no")
    if target := RECORDED[entity].references.get(name):
        return entry.names.get(f"{target}/{value}", f"#{value}")
    if name.endswith("_usd_cents"):
        return fmt_usd(value)
    if name.endswith("_cents"):
        return fmt_eur(value)
    if name in ("rate", "withholding_rate", "annual_rate"):
        return fmt_pct(value)
    if name == "kind":
        return translate(locale, f"{_KINDS[entity]}.{value}")
    if name in ("tier", "account_type"):
        return translate(locale, f"{name}.{value}")
    if name == "group":
        return translate(locale, f"category_group.{value}")
    if name == "status":
        return translate(locale, f"history.status.{value}")
    if entity == "settings" and name == "key":
        return translate(locale, f"history.setting.{value}")
    return str(value)


def _name(row: ChangedRow, entry: HistoryEntry, locale: str) -> str:
    """What the user would call it."""
    state: _Row = row.after or row.before or {}

    def shown(name: str) -> str:
        return _format(row.entity, name, state[name], entry, locale)

    match row.entity:
        case "txns":
            called = state["comment"] or state["category"]
            parts = [called, shown("amount_cents")] if called else [shown("amount_cents")]
        case "recurring_rules":
            parts = [shown("description")]
        case "recurring_events":
            parts = [shown("rule_id"), shown("period")]
        case "txn_notes":
            parts = [shown("text")]
        case "accounts":
            parts = [shown("code")]
        case "valuations":
            parts = [shown("account_id"), shown("period")]
        case "payslips":
            parts = [shown("person_id"), shown("period")]
        case "trades" | "usd_events":
            called = (
                shown("kind"),
                state["qty"],
                state["instrument_id"] and shown("instrument_id"),
            )
            parts = [" ".join(str(word) for word in called if word), shown("date")]
        case "instruments":
            parts = [shown("ticker")]
        case "prices":
            parts = [shown("instrument_id"), shown("price_cents")]
        case "tax_brackets":
            parts = [shown("lower_cents")]
        case "settings":
            parts = [shown("key")]
        case "category_groups":
            parts = [shown("category")]
        case "expected_yields":
            parts = [shown("account_id")]
        case _:  # people and agents
            parts = [shown("name")]
    text = " · ".join(parts)
    return text if len(text) <= _LONG else text[: _LONG - 1] + "…"


def _about(entry: HistoryEntry) -> list[ChangedRow]:
    """The rows that say what was done. For an undoing, what it undid."""
    rows = entry.rows
    if entry.kind == "undo":  # in the opposite order
        rows = [r.model_copy(update={"before": r.after, "after": r.before}) for r in rows[::-1]]
    subject = next(name for name in _SUBJECTS if any(r.entity == name for r in rows))
    return [r for r in rows if r.entity == subject]


def _verb(rows: list[ChangedRow]) -> str:
    if rows[0].entity in ("settings", "category_groups"):
        return "changed"  # one that is not stored yet has its default value
    actions = {
        "changed" if r.before and r.after else "removed" if r.after is None else "added"
        for r in rows
    }
    action = actions.pop() if len(actions) == 1 else "changed"
    if rows[0].entity == "recurring_events" and action == "added":
        return "skipped" if all((r.after or {})["status"] == "skipped" for r in rows) else "posted"
    if rows[0].entity == "agents" and action == "removed":
        return "revoked"
    return action


def sentence(entry: HistoryEntry, locale: str) -> str:
    """What was done, such as "Added entry: Lunch · 12,00 €"."""
    rows = _about(entry)
    entity = rows[0].entity
    names = [_name(row, entry, locale) for row in rows]
    if (
        entity == "recurring_events"
        and len({(r.after or r.before or {})["period"] for r in rows}) == 1
    ):
        # The same month for all of them: it is said once.
        month = (rows[0].after or rows[0].before or {})["period"]
        names = [name.removesuffix(f" · {month}") for name in names]
        suffix = f" · {month}"
    else:
        suffix = ""
    listed = ", ".join(names[:_FEW_NAMES])
    if len(names) > _FEW_NAMES:
        listed = translate(locale, "history.and_more", names=listed, count=len(names) - _FEW_NAMES)
    what = translate(
        locale,
        f"history.verb.{_verb(rows)}",
        what=translate(locale, f"history.entity.{entity}"),
    )
    text = what if entity == "tax_brackets" else f"{what}: {listed}{suffix}"
    return text if entry.kind == "change" else translate(locale, f"history.{entry.kind}", what=text)


def maker(change: Change, locale: str) -> str:
    return change.agent_name or translate(locale, f"history.made_by.{change.made_by}")


def details(entry: HistoryEntry, locale: str) -> list[RowDetails]:
    """The fields that have changed, or all that have something if it was added or removed."""
    result: list[RowDetails] = []
    entries = {int(row.key) for row in entry.rows if row.entity == "txns"}
    for row in entry.rows:
        before, after = row.before or {}, row.after or {}
        if row.entity == "recurring_events" and (after or before)["txn_id"] in entries:
            continue  # a month that was posted: its entry says the same, and more
        fields = [
            ChangedField(
                label=translate(locale, f"history.field.{name}"),
                before=_format(row.entity, name, before.get(name), entry, locale),
                after=_format(row.entity, name, after.get(name), entry, locale),
            )
            for name in (before or after)
            if name not in HIDDEN_FIELDS and before.get(name) != after.get(name)
        ]
        what = translate(locale, f"history.entity.{row.entity}")
        title = f"{what[:1].upper()}{what[1:]}: {_name(row, entry, locale)}"
        result.append(RowDetails(title=title, fields=fields))
    return result


def refusal(blocker: UndoBlocker, locale: str, local_time: str = "") -> str:
    """Why it cannot be undone. `local_time` is when the later change was made."""
    if blocker.change is None:
        return translate(locale, f"history.blocked.{blocker.reason}")
    what = sentence(blocker.change, locale)
    return translate(locale, "history.blocked.later_change", what=what, at=local_time)
