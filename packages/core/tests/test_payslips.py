import pytest

from patrimonio_core.errors import DomainError, NotFoundError
from patrimonio_core.memory import InMemoryStorage
from patrimonio_core.models import Maker, PayslipAmounts, PayslipProblem, PayslipReading, Person
from patrimonio_core.recording import recording
from patrimonio_core.schemas import PersonUpdate
from patrimonio_core.services import history, payslips
from patrimonio_core.services.people import update_person
from patrimonio_core.storage import Storage

pytestmark = pytest.mark.unit


@pytest.fixture(name="alice")
def alice_fixture(storage: Storage) -> Person:
    return storage.people.save(
        Person(
            name="Alice",
            gross_cents=1,
            net_before_taxes_cents=2,
            net_taxable_cents=3,
            net_taxable_avg_cents=4,
            withholding_rate=0.1,
        )
    )


def _reading(taxable: int, period: str | None = None) -> PayslipReading:
    amounts = PayslipAmounts(
        gross_cents=taxable + 2,
        net_before_taxes_cents=taxable - 2,
        net_taxable_cents=taxable,
        withholding_rate=taxable / 1000,
    )
    return PayslipReading(amounts=amounts, period=period)


def _amounts(person: Person, storage: Storage) -> tuple[int, int, int, int]:
    now = storage.people.get(person.id)
    assert now is not None
    return (
        now.gross_cents,
        now.net_before_taxes_cents,
        now.net_taxable_cents,
        now.net_taxable_avg_cents,
    )


def test_salary_is_that_of_the_latest(storage: Storage, alice: Person) -> None:
    payslips.record_payslip(_reading(100, "2026-11"), storage, alice.id)
    assert _amounts(alice, storage) == (102, 98, 100, 100)
    payslips.record_payslip(_reading(201, "2026-12"), storage, alice.id)
    assert _amounts(alice, storage) == (203, 199, 201, 151)  # 150.5
    # An older one counts only for the average.
    payslips.record_payslip(_reading(299, "2026-10"), storage, alice.id)
    assert _amounts(alice, storage) == (203, 199, 201, 200)
    assert [p.period for p in payslips.list_payslips(storage)] == ["2026-12", "2026-11", "2026-10"]


def test_rate_is_that_of_the_latest(storage: Storage, alice: Person) -> None:
    for cents, period in ((200, "2026-12"), (100, "2026-11")):
        payslips.record_payslip(_reading(cents, period), storage, alice.id)
    person = storage.people.get(alice.id)
    assert person and person.withholding_rate == 0.2


def test_average_of_twelve_months(storage: Storage, alice: Person) -> None:
    payslips.record_payslip(_reading(900, "2025-12"), storage, alice.id)  # too old
    for month in (1, 5, 12):
        payslips.record_payslip(_reading(100 * month, f"2026-{month:02d}"), storage, alice.id)
    assert _amounts(alice, storage)[3] == 600
    assert len(payslips.averaged(storage.payslips.all(), alice.id)) == 3


def test_people_are_apart(storage: Storage, alice: Person) -> None:
    bruno = storage.people.save(alice.model_copy(update={"id": 0, "name": "Bruno"}))
    payslips.record_payslip(_reading(100, "2026-12"), storage, alice.id)
    assert _amounts(bruno, storage) == (1, 2, 3, 4)


def test_same_month_again_replaces_it(storage: Storage, alice: Person) -> None:
    payslips.record_payslip(_reading(100, "2026-12"), storage, alice.id)
    payslips.record_payslip(_reading(200, "2026-12"), storage, alice.id)
    assert len(storage.payslips.all()) == 1
    assert _amounts(alice, storage)[2:] == (200, 200)


def test_month_said_by_the_user(storage: Storage, alice: Person) -> None:
    refused = payslips.record_payslip(_reading(100), storage, alice.id)
    assert refused.problem and refused.problem.reason == "no_month"
    assert storage.payslips.all() == []
    saved = payslips.record_payslip(_reading(100, "2026-11"), storage, alice.id, "2026-12")
    assert saved.period == "2026-12"
    assert storage.payslips.get((alice.id, "2026-12"))


def test_person_named_in_the_payslip(storage: Storage, alice: Person) -> None:
    bruno = storage.people.save(alice.model_copy(update={"id": 0, "name": "Bruno"}))
    named = _reading(100, "2026-12").model_copy(update={"text": "Monsieur Bruno SILVA COSTA"})
    assert payslips.record_payslip(named, storage).person_id == bruno.id
    # What the user says comes first.
    assert payslips.record_payslip(named, storage, alice.id).person_id == alice.id
    assert len(storage.payslips.all()) == 2

    refused = payslips.record_payslip(_reading(100, "2026-11"), storage)
    assert refused.problem and refused.problem.reason == "no_person"
    assert len(storage.payslips.all()) == 2


def test_refused_payslip_is_not_kept(storage: Storage, alice: Person) -> None:
    reading = PayslipReading(problem=PayslipProblem(reason="missing", fields=["gross_cents"]))
    assert payslips.record_payslip(reading, storage, alice.id) == reading
    assert storage.payslips.all() == []
    assert _amounts(alice, storage) == (1, 2, 3, 4)


def test_deleting(storage: Storage, alice: Person) -> None:
    payslips.record_payslip(_reading(100, "2026-11"), storage, alice.id)
    payslips.record_payslip(_reading(200, "2026-12"), storage, alice.id)
    payslips.delete_payslip(alice.id, "2026-12", storage)
    assert _amounts(alice, storage) == (102, 98, 100, 100)
    payslips.delete_payslip(alice.id, "2026-11", storage)
    assert _amounts(alice, storage) == (102, 98, 100, 100)
    with pytest.raises(NotFoundError, match="Alice has no payslip for 2026-11"):
        payslips.delete_payslip(alice.id, "2026-11", storage)


def test_average_is_not_edited_while_there_are_payslips(storage: Storage, alice: Person) -> None:
    update_person(alice.id, PersonUpdate(net_taxable_avg_cents=5), storage)
    payslips.record_payslip(_reading(100, "2026-12"), storage, alice.id)
    with pytest.raises(DomainError, match="computed from the payslips"):
        update_person(alice.id, PersonUpdate(net_taxable_avg_cents=5), storage)
    assert update_person(alice.id, PersonUpdate(gross_cents=7), storage).gross_cents == 7


def test_undoing(alice: Person, storage: InMemoryStorage) -> None:
    with recording(storage, Maker(made_by="web")) as recorder:
        payslips.record_payslip(_reading(100, "2026-12"), recorder, alice.id)
    entry = history.list_history(storage).entries[0]
    assert entry.names == {f"people/{alice.id}": "Alice"}
    with recording(storage, Maker(made_by="web")) as recorder:
        history.undo(entry.change.id, recorder)
    assert storage.payslips.all() == []
    assert _amounts(alice, storage) == (1, 2, 3, 4)
