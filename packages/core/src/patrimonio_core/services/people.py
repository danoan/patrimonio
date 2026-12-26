from patrimonio_core.errors import DomainError, NotFoundError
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
    updated = apply_update(person, changes)
    if updated.net_taxable_avg_cents != person.net_taxable_avg_cents and any(
        payslip.person_id == person_id for payslip in storage.payslips.all()
    ):
        raise DomainError("the average net taxable income is computed from the payslips")
    return storage.people.save(updated)
