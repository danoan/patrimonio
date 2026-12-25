from patrimonio_core.errors import NotFoundError
from patrimonio_core.models import Person
from patrimonio_core.schemas import PersonCreate, PersonUpdate, apply_update
from patrimonio_core.storage import Storage


def require_person(person_id: int, storage: Storage) -> Person:
    person = storage.people.get(person_id)
    if person is None:
        raise NotFoundError(f"Person {person_id} not found")
    return person


def create_person(data: PersonCreate, storage: Storage) -> Person:
    return storage.people.save(Person(**data.model_dump()))


def update_person(person_id: int, changes: PersonUpdate, storage: Storage) -> Person:
    person = require_person(person_id, storage)
    return storage.people.save(apply_update(person, changes))
