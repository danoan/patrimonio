import pytest

from patrimonio_core.schemas import AccountCreate, AccountUpdate
from patrimonio_core.services.accounts import (
    create_account,
    deactivate_account,
    get_account,
    get_account_by_id,
    list_accounts,
    update_account,
)
from patrimonio_core.storage import Storage


@pytest.mark.unit
def test_create_account(storage: Storage) -> None:
    data = AccountCreate(
        code="CC-TEST",
        name="Test Account",
        tier="immediate",
        opening_cents=50000,
        opening_date="2024-01-01",
    )
    account = create_account(data, storage)
    assert account.id is not None
    assert account.code == "CC-TEST"
    assert account.tier == "immediate"
    assert account.opening_cents == 50000
    assert account.account_type == "checking"


@pytest.mark.unit
def test_create_account_with_type(storage: Storage) -> None:
    data = AccountCreate(
        code="SV-TEST",
        name="Savings Account",
        tier="allocated",
        account_type="savings",
        opening_date="2024-01-01",
    )
    account = create_account(data, storage)
    assert account.account_type == "savings"


@pytest.mark.unit
def test_create_duplicate_code_raises(storage: Storage) -> None:
    data = AccountCreate(code="DUPL", name="A", tier="immediate", opening_date="2024-01-01")
    create_account(data, storage)
    with pytest.raises(ValueError, match="already exists"):
        create_account(data, storage)


@pytest.mark.unit
def test_get_account_by_code(storage: Storage) -> None:
    data = AccountCreate(
        code="GET-TEST", name="Get Test", tier="deferred", opening_date="2024-01-01"
    )
    created = create_account(data, storage)
    found = get_account("GET-TEST", storage)
    assert found is not None
    assert found.id == created.id


@pytest.mark.unit
def test_get_account_missing_returns_none(storage: Storage) -> None:
    assert get_account("NONEXISTENT", storage) is None


@pytest.mark.unit
def test_get_account_by_id(storage: Storage) -> None:
    data = AccountCreate(
        code="ID-TEST", name="ID Test", tier="allocated", opening_date="2024-01-01"
    )
    created = create_account(data, storage)
    found = get_account_by_id(created.id, storage)
    assert found is not None
    assert found.code == "ID-TEST"


@pytest.mark.unit
def test_list_accounts_active_only(storage: Storage) -> None:
    data1 = AccountCreate(code="ACTIVE", name="Active", tier="immediate", opening_date="2024-01-01")
    a = create_account(data1, storage)
    deactivate_account(a.id, storage)

    data2 = AccountCreate(
        code="STILL-ACTIVE", name="Still Active", tier="immediate", opening_date="2024-01-01"
    )
    create_account(data2, storage)

    active = list_accounts(storage, active_only=True)
    codes = [acc.code for acc in active]
    assert "STILL-ACTIVE" in codes
    assert "ACTIVE" not in codes


@pytest.mark.unit
def test_list_accounts_all(storage: Storage) -> None:
    data1 = AccountCreate(code="ALL1", name="All1", tier="immediate", opening_date="2024-01-01")
    a = create_account(data1, storage)
    deactivate_account(a.id, storage)
    data2 = AccountCreate(code="ALL2", name="All2", tier="immediate", opening_date="2024-01-01")
    create_account(data2, storage)
    all_accounts = list_accounts(storage, active_only=False)
    codes = [acc.code for acc in all_accounts]
    assert "ALL1" in codes
    assert "ALL2" in codes


@pytest.mark.unit
def test_rename_account(storage: Storage) -> None:
    data = AccountCreate(
        code="RENAME", name="Old Name", tier="immediate", opening_date="2024-01-01"
    )
    a = create_account(data, storage)
    updated = update_account(a.id, AccountUpdate(name="New Name"), storage)
    assert updated.name == "New Name"


@pytest.mark.unit
def test_rename_nonexistent_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        update_account(999, AccountUpdate(name="X"), storage)


@pytest.mark.unit
def test_retier_account(storage: Storage) -> None:
    data = AccountCreate(code="RETIER", name="Retier", tier="immediate", opening_date="2024-01-01")
    a = create_account(data, storage)
    updated = update_account(a.id, AccountUpdate(tier="deferred"), storage)
    assert updated.tier == "deferred"


@pytest.mark.unit
def test_retier_invalid_tier_raises(storage: Storage) -> None:
    data = AccountCreate(code="RTINV", name="RT Inv", tier="immediate", opening_date="2024-01-01")
    a = create_account(data, storage)
    with pytest.raises(ValueError):
        update_account(a.id, AccountUpdate(tier="Invalid"), storage)


@pytest.mark.unit
def test_retype_account(storage: Storage) -> None:
    data = AccountCreate(code="RETYPE", name="Retype", tier="immediate", opening_date="2024-01-01")
    a = create_account(data, storage)
    updated = update_account(a.id, AccountUpdate(account_type="variable"), storage)
    assert updated.account_type == "variable"


@pytest.mark.unit
def test_retype_invalid_account_type_raises(storage: Storage) -> None:
    data = AccountCreate(code="RTYINV", name="RTY Inv", tier="immediate", opening_date="2024-01-01")
    a = create_account(data, storage)
    with pytest.raises(ValueError):
        update_account(a.id, AccountUpdate(account_type="Invalid"), storage)


@pytest.mark.unit
def test_deactivate_account(storage: Storage) -> None:
    data = AccountCreate(code="DEACT", name="Deact", tier="immediate", opening_date="2024-01-01")
    a = create_account(data, storage)
    deactivated = deactivate_account(a.id, storage)
    assert deactivated.active == 0


@pytest.mark.unit
def test_update_field_name(storage: Storage) -> None:
    data = AccountCreate(code="UF1", name="Old", tier="immediate", opening_date="2024-01-01")
    a = create_account(data, storage)
    updated = update_account(a.id, AccountUpdate.model_validate({"name": "New"}), storage)
    assert updated.name == "New"


@pytest.mark.unit
def test_update_field_tier(storage: Storage) -> None:
    data = AccountCreate(code="UF2", name="UF2", tier="immediate", opening_date="2024-01-01")
    a = create_account(data, storage)
    updated = update_account(a.id, AccountUpdate.model_validate({"tier": "allocated"}), storage)
    assert updated.tier == "allocated"


@pytest.mark.unit
def test_update_field_account_type(storage: Storage) -> None:
    data = AccountCreate(code="UF7", name="UF7", tier="immediate", opening_date="2024-01-01")
    a = create_account(data, storage)
    updated = update_account(
        a.id, AccountUpdate.model_validate({"account_type": "savings"}), storage
    )
    assert updated.account_type == "savings"


@pytest.mark.unit
def test_update_field_currency(storage: Storage) -> None:
    data = AccountCreate(code="UF3", name="UF3", tier="immediate", opening_date="2024-01-01")
    a = create_account(data, storage)
    updated = update_account(a.id, AccountUpdate.model_validate({"currency": "USD"}), storage)
    assert updated.currency == "USD"


@pytest.mark.unit
def test_update_field_invalid_currency_raises(storage: Storage) -> None:
    data = AccountCreate(code="UF4", name="UF4", tier="immediate", opening_date="2024-01-01")
    a = create_account(data, storage)
    with pytest.raises(ValueError):
        update_account(a.id, AccountUpdate.model_validate({"currency": "GBP"}), storage)


@pytest.mark.unit
def test_update_field_opening_cents_and_date(storage: Storage) -> None:
    data = AccountCreate(code="UF5", name="UF5", tier="immediate", opening_date="2024-01-01")
    a = create_account(data, storage)
    updated = update_account(a.id, AccountUpdate.model_validate({"opening_cents": 12345}), storage)
    assert updated.opening_cents == 12345
    updated = update_account(
        a.id, AccountUpdate.model_validate({"opening_date": "2024-05-01"}), storage
    )
    assert updated.opening_date == "2024-05-01"


@pytest.mark.unit
def test_update_field_unknown_field_raises(storage: Storage) -> None:
    data = AccountCreate(code="UF6", name="UF6", tier="immediate", opening_date="2024-01-01")
    a = create_account(data, storage)
    with pytest.raises(ValueError, match="Extra inputs are not permitted"):
        update_account(a.id, AccountUpdate.model_validate({"code": "NEW-CODE"}), storage)


@pytest.mark.unit
def test_update_field_missing_account_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        update_account(9999, AccountUpdate.model_validate({"name": "X"}), storage)
