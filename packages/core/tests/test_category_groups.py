import pytest
from pydantic import ValidationError

from patrimonio_core.errors import NotFoundError
from patrimonio_core.memory import InMemoryStorage
from patrimonio_core.models import Maker, RecurringRule, Txn
from patrimonio_core.recording import recording
from patrimonio_core.schemas import CategoryGroupInput
from patrimonio_core.services import history
from patrimonio_core.services.category_groups import choose_group, list_category_groups
from patrimonio_core.storage import Storage

pytestmark = pytest.mark.unit


def _groups(storage: Storage) -> dict[str, str]:
    return {row.category: row.group for row in list_category_groups(storage)}


@pytest.fixture(name="storage")
def storage_fixture() -> InMemoryStorage:
    storage = InMemoryStorage()
    storage.txns.save(Txn(date="2026-01-01", amount_cents=1, category="Travel"))
    storage.recurring_rules.save(
        RecurringRule(kind="fixed", description="Rent", amount_cents=1, category="Home")
    )
    return storage


def test_every_category_is_in_expenses_until_another_group_is_chosen(
    storage: InMemoryStorage,
) -> None:
    assert _groups(storage) == {"Home": "expenses", "Travel": "expenses"}
    choose_group(CategoryGroupInput(category="Travel", group="leisure"), storage)
    assert _groups(storage) == {"Home": "expenses", "Travel": "leisure"}
    choose_group(CategoryGroupInput(category="Travel", group="expenses"), storage)
    assert _groups(storage) == {"Home": "expenses", "Travel": "expenses"}


def test_only_known_groups_and_categories(storage: InMemoryStorage) -> None:
    with pytest.raises(ValidationError):
        CategoryGroupInput(category="Travel", group="other")
    with pytest.raises(NotFoundError):
        choose_group(CategoryGroupInput(category="Unknown", group="leisure"), storage)


def test_the_choice_can_be_undone(storage: InMemoryStorage) -> None:
    with recording(storage, Maker(made_by="web")) as recorded:
        choose_group(CategoryGroupInput(category="Travel", group="leisure"), recorded)
    [entry] = history.list_history(storage).entries
    with recording(storage, Maker(made_by="web")) as recorded:
        history.undo(entry.change.id, recorded)
    assert _groups(storage)["Travel"] == "expenses"
