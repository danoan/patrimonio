import pytest

from patrimonio_core.models import Person
from patrimonio_core.schemas import PersonUpdate
from patrimonio_core.services.people import update_person
from patrimonio_core.storage import Storage


def _add_person(
    storage: Storage,
    name: str = "Daniel",
    gross: int = 400000,
    withholding_rate: float = 0.2,
    net_before_taxes: int = 320000,
    net_taxable: int = 320000,
) -> Person:
    p = Person(
        name=name,
        gross_cents=gross,
        net_before_taxes_cents=net_before_taxes,
        net_taxable_cents=net_taxable,
        net_taxable_avg_cents=net_taxable,
        withholding_rate=withholding_rate,
    )
    return storage.people.save(p)


@pytest.mark.unit
def test_update_field_name(storage: Storage) -> None:
    p = _add_person(storage)
    updated = update_person(p.id, PersonUpdate.model_validate({"name": "Sofia"}), storage)
    assert updated.name == "Sofia"


@pytest.mark.unit
def test_update_field_gross_cents(storage: Storage) -> None:
    p = _add_person(storage)
    updated = update_person(p.id, PersonUpdate.model_validate({"gross_cents": 350000}), storage)
    assert updated.gross_cents == 350000


@pytest.mark.unit
def test_update_field_net_before_taxes_cents(storage: Storage) -> None:
    p = _add_person(storage)
    updated = update_person(
        p.id, PersonUpdate.model_validate({"net_before_taxes_cents": 320000}), storage
    )
    assert updated.net_before_taxes_cents == 320000


@pytest.mark.unit
def test_update_field_net_taxable_cents(storage: Storage) -> None:
    p = _add_person(storage)
    updated = update_person(
        p.id, PersonUpdate.model_validate({"net_taxable_cents": 330000}), storage
    )
    assert updated.net_taxable_cents == 330000


@pytest.mark.unit
def test_update_field_net_taxable_avg_cents(storage: Storage) -> None:
    p = _add_person(storage)
    updated = update_person(
        p.id, PersonUpdate.model_validate({"net_taxable_avg_cents": 310000}), storage
    )
    assert updated.net_taxable_avg_cents == 310000


@pytest.mark.unit
def test_update_field_withholding_rate(storage: Storage) -> None:
    p = _add_person(storage)
    updated = update_person(p.id, PersonUpdate.model_validate({"withholding_rate": 0.224}), storage)
    assert updated.withholding_rate == pytest.approx(0.224)


@pytest.mark.unit
def test_update_field_empty_name_raises(storage: Storage) -> None:
    p = _add_person(storage)
    with pytest.raises(ValueError, match="required"):
        update_person(p.id, PersonUpdate.model_validate({"name": ""}), storage)


@pytest.mark.unit
def test_update_field_invalid_gross_raises(storage: Storage) -> None:
    p = _add_person(storage)
    with pytest.raises(ValueError, match="valid integer"):
        update_person(p.id, PersonUpdate.model_validate({"gross_cents": "abc"}), storage)


@pytest.mark.unit
def test_update_field_invalid_rate_raises(storage: Storage) -> None:
    p = _add_person(storage)
    with pytest.raises(ValueError, match="valid number"):
        update_person(p.id, PersonUpdate.model_validate({"withholding_rate": "abc"}), storage)


@pytest.mark.unit
def test_update_field_unknown_field_raises(storage: Storage) -> None:
    p = _add_person(storage)
    with pytest.raises(ValueError, match="Extra inputs are not permitted"):
        update_person(p.id, PersonUpdate.model_validate({"id": "1"}), storage)


@pytest.mark.unit
def test_update_field_missing_person_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        update_person(9999, PersonUpdate.model_validate({"name": "X"}), storage)
