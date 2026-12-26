"""The group each category belongs to. Only what was chosen is stored: the others are expenses."""

from patrimonio_core.errors import NotFoundError
from patrimonio_core.models import CategoryGroup
from patrimonio_core.schemas import CategoryGroupInput
from patrimonio_core.services.ledger import list_categories
from patrimonio_core.storage import Storage


def list_category_groups(storage: Storage) -> list[CategoryGroup]:
    """One for each category in use, in order."""
    chosen = {row.category: row for row in storage.category_groups.all()}
    return [chosen.get(name, CategoryGroup(category=name)) for name in list_categories(storage)]


def choose_group(data: CategoryGroupInput, storage: Storage) -> list[CategoryGroup]:
    if data.category not in list_categories(storage):
        raise NotFoundError(f"Category {data.category} not found")
    storage.category_groups.save(CategoryGroup(category=data.category, group=data.group))
    return list_category_groups(storage)
