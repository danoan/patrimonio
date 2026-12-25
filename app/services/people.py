from sqlmodel import Session

from app.models.tables import Person
from app.money import parse_cents, parse_percent

_EDITABLE_FIELDS = {
    "name",
    "gross_cents",
    "net_before_taxes_cents",
    "net_taxable_cents",
    "net_taxable_avg_cents",
    "withholding_rate",
}


def update_field(person_id: int, field: str, raw_value: str, session: Session) -> Person:
    if field not in _EDITABLE_FIELDS:
        raise ValueError(f"field '{field}' is not editable")
    person = session.get(Person, person_id)
    if person is None:
        raise ValueError(f"Person {person_id} not found")

    if field == "name":
        if not raw_value:
            raise ValueError("name is required")
        person.name = raw_value
    elif field == "gross_cents":
        try:
            person.gross_cents = parse_cents(raw_value)
        except ValueError as exc:
            raise ValueError("invalid amount") from exc
    elif field == "net_before_taxes_cents":
        try:
            person.net_before_taxes_cents = parse_cents(raw_value)
        except ValueError as exc:
            raise ValueError("invalid amount") from exc
    elif field == "net_taxable_cents":
        try:
            person.net_taxable_cents = parse_cents(raw_value)
        except ValueError as exc:
            raise ValueError("invalid amount") from exc
    elif field == "net_taxable_avg_cents":
        try:
            person.net_taxable_avg_cents = parse_cents(raw_value)
        except ValueError as exc:
            raise ValueError("invalid amount") from exc
    elif field == "withholding_rate":
        try:
            person.withholding_rate = parse_percent(raw_value)
        except ValueError as exc:
            raise ValueError("invalid rate") from exc

    session.add(person)
    session.commit()
    session.refresh(person)
    return person
