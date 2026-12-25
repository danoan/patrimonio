import pytest

from patrimonio_core.errors import DomainError, NotFoundError
from patrimonio_core.models import Account, RecurringRule, Txn, TxnFilter
from patrimonio_core.schemas import TxnCreate, TxnUpdate
from patrimonio_core.services.balances import balance
from patrimonio_core.services.ledger import (
    account_statement,
    add_txn_note,
    create_txn,
    delete_txn,
    delete_txn_note,
    is_resolved,
    list_categories,
    list_pending_txns,
    list_txn_notes,
    list_txns,
    recent_txns,
    require_txn,
    resolve_txn,
    search_txns,
    set_needs_resolution,
    txn_note_counts,
    unresolve_txn,
    update_txn,
)
from patrimonio_core.storage import Storage


def _make_account(storage: Storage, code: str, opening: int = 0) -> Account:
    a = Account(
        code=code, name=code, tier="immediate", opening_cents=opening, opening_date="2024-01-01"
    )
    return storage.accounts.save(a)


@pytest.mark.unit
def test_create_txn_inflow(storage: Storage) -> None:
    acc = _make_account(storage, "L1")
    data = TxnCreate(date="2024-06-01", to_account=acc.id, amount_cents=5000)
    txn = create_txn(data, storage)
    assert txn.id is not None
    assert txn.amount_cents == 5000
    assert txn.to_account == acc.id


@pytest.mark.unit
def test_create_txn_missing_account_raises(storage: Storage) -> None:
    data = TxnCreate(date="2024-06-01", to_account=9999, amount_cents=100)
    with pytest.raises(ValueError, match="not found"):
        create_txn(data, storage)


@pytest.mark.unit
def test_account_statement_running_balance(storage: Storage) -> None:
    acc = _make_account(storage, "L2", opening=10000)
    create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=2000), storage)
    create_txn(TxnCreate(date="2024-01-02", from_account=acc.id, amount_cents=500), storage)

    rows = account_statement(acc.id, storage)
    assert len(rows) == 2
    # After inflow: 10000 + 2000 = 12000
    assert rows[0].running_balance == 12000
    assert rows[0].direction == "in"
    # After outflow: 12000 - 500 = 11500
    assert rows[1].running_balance == 11500
    assert rows[1].direction == "out"


@pytest.mark.unit
def test_account_statement_empty(storage: Storage) -> None:
    acc = _make_account(storage, "L3", opening=5000)
    rows = account_statement(acc.id, storage)
    assert rows == []


@pytest.mark.unit
def test_account_statement_missing_account_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        account_statement(9999, storage)


@pytest.mark.unit
def test_recent_txns_order(storage: Storage) -> None:
    acc = _make_account(storage, "L4")
    create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    create_txn(TxnCreate(date="2024-06-01", to_account=acc.id, amount_cents=200), storage)
    create_txn(TxnCreate(date="2024-03-01", to_account=acc.id, amount_cents=300), storage)

    txns = recent_txns(storage, limit=10)
    dates = [t.date for t in txns]
    assert dates == sorted(dates, reverse=True)


@pytest.mark.unit
def test_list_txns_filters_by_date_range(storage: Storage) -> None:
    acc = _make_account(storage, "L5")
    create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    create_txn(TxnCreate(date="2024-06-01", to_account=acc.id, amount_cents=200), storage)
    create_txn(TxnCreate(date="2024-12-01", to_account=acc.id, amount_cents=300), storage)

    result = list_txns(storage, TxnFilter(date_from="2024-02-01", date_to="2024-11-01"))
    assert [t.date for t in result.txns] == ["2024-06-01"]
    assert result.total == 1
    assert result.total_pages == 1


@pytest.mark.unit
def test_list_txns_pagination(storage: Storage) -> None:
    acc = _make_account(storage, "L6")
    for i in range(5):
        create_txn(
            TxnCreate(date=f"2024-01-0{i + 1}", to_account=acc.id, amount_cents=100), storage
        )

    page1 = list_txns(storage, page=1, page_size=2)
    assert len(page1.txns) == 2
    assert page1.total == 5
    assert page1.total_pages == 3
    assert page1.txns[0].date == "2024-01-05"

    page3 = list_txns(storage, page=3, page_size=2)
    assert len(page3.txns) == 1
    assert page3.txns[0].date == "2024-01-01"


@pytest.mark.unit
def test_list_txns_page_out_of_range_clamps_to_last(storage: Storage) -> None:
    acc = _make_account(storage, "L7")
    create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)

    result = list_txns(storage, page=99, page_size=10)
    assert result.page == 1
    assert len(result.txns) == 1


@pytest.mark.unit
def test_list_txns_empty(storage: Storage) -> None:
    result = list_txns(storage)
    assert result.txns == []
    assert result.total == 0
    assert result.total_pages == 1
    assert result.page == 1


@pytest.mark.unit
def test_list_txns_excludes_pending(storage: Storage) -> None:
    acc = _make_account(storage, "L9")
    create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    pending = create_txn(
        TxnCreate(date="2024-01-02", to_account=acc.id, amount_cents=200, needs_resolution=True),
        storage,
    )

    result = list_txns(storage)
    assert pending.id not in [t.id for t in result.txns]
    assert result.total == 1


@pytest.mark.unit
def test_list_pending_txns_returns_unresolved_flagged_only(storage: Storage) -> None:
    acc = _make_account(storage, "L10")
    regular = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    pending = create_txn(
        TxnCreate(date="2024-01-02", to_account=acc.id, amount_cents=200, needs_resolution=True),
        storage,
    )
    flagged_and_resolved = create_txn(
        TxnCreate(date="2024-01-03", to_account=acc.id, amount_cents=300, needs_resolution=True),
        storage,
    )
    resolve_txn(flagged_and_resolved.id, storage, resolution_note="done")

    result = list_pending_txns(storage)

    ids = [t.id for t in result]
    assert ids == [pending.id]
    assert regular.id not in ids
    assert flagged_and_resolved.id not in ids


@pytest.mark.unit
def test_list_pending_txns_order_by_date_desc(storage: Storage) -> None:
    acc = _make_account(storage, "L11")
    older = create_txn(
        TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100, needs_resolution=True),
        storage,
    )
    newer = create_txn(
        TxnCreate(date="2024-02-01", to_account=acc.id, amount_cents=100, needs_resolution=True),
        storage,
    )

    result = list_pending_txns(storage)
    assert [t.id for t in result] == [newer.id, older.id]


@pytest.mark.unit
def test_delete_txn_removes_it(storage: Storage) -> None:
    acc = _make_account(storage, "L8", opening=10000)
    txn = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=2000), storage)

    delete_txn(txn.id, storage)

    rows = account_statement(acc.id, storage)
    assert rows == []


@pytest.mark.unit
def test_delete_txn_missing_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        delete_txn(9999, storage)


@pytest.mark.unit
def test_update_txn_date(storage: Storage) -> None:
    acc = _make_account(storage, "U1")
    txn = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    updated = update_txn(txn.id, TxnUpdate.model_validate({"date": "2024-02-15"}), storage)
    assert updated.date == "2024-02-15"


@pytest.mark.unit
def test_update_txn_amount(storage: Storage) -> None:
    acc = _make_account(storage, "U2")
    txn = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    updated = update_txn(txn.id, TxnUpdate.model_validate({"amount_cents": 1234}), storage)
    assert updated.amount_cents == 1234


@pytest.mark.unit
def test_update_txn_category_and_comment(storage: Storage) -> None:
    acc = _make_account(storage, "U3")
    txn = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    updated = update_txn(txn.id, TxnUpdate.model_validate({"category": "Fixed expense"}), storage)
    assert updated.category == "Fixed expense"
    updated = update_txn(txn.id, TxnUpdate.model_validate({"comment": ""}), storage)
    assert updated.comment is None


@pytest.mark.unit
def test_update_txn_tags(storage: Storage) -> None:
    acc = _make_account(storage, "U3B")
    txn = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    updated = update_txn(txn.id, TxnUpdate.model_validate({"tags": "home, groceries"}), storage)
    assert updated.tags == "home, groceries"
    updated = update_txn(txn.id, TxnUpdate.model_validate({"tags": ""}), storage)
    assert updated.tags is None


@pytest.mark.unit
def test_update_txn_invalid_field_raises(storage: Storage) -> None:
    acc = _make_account(storage, "U4")
    txn = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    with pytest.raises(ValueError, match="Extra inputs are not permitted"):
        update_txn(txn.id, TxnUpdate.model_validate({"recurring_id": "1"}), storage)


@pytest.mark.unit
def test_update_txn_missing_txn_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        update_txn(9999, TxnUpdate.model_validate({"date": "2024-01-01"}), storage)


@pytest.mark.unit
def test_update_txn_invalid_amount_raises(storage: Storage) -> None:
    acc = _make_account(storage, "U5")
    txn = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    with pytest.raises(ValueError, match="valid integer"):
        update_txn(txn.id, TxnUpdate.model_validate({"amount_cents": "abc"}), storage)
    with pytest.raises(ValueError, match="positive"):
        update_txn(txn.id, TxnUpdate.model_validate({"amount_cents": 0}), storage)


@pytest.mark.unit
def test_update_txn_empty_date_raises(storage: Storage) -> None:
    acc = _make_account(storage, "U6")
    txn = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    with pytest.raises(ValueError, match="required"):
        update_txn(txn.id, TxnUpdate.model_validate({"date": ""}), storage)


@pytest.mark.unit
def test_create_txn_with_needs_resolution_flag(storage: Storage) -> None:
    acc = _make_account(storage, "R1")
    data = TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100, needs_resolution=True)
    txn = create_txn(data, storage)
    assert txn.needs_resolution == 1


@pytest.mark.unit
def test_create_txn_defaults_needs_resolution_false(storage: Storage) -> None:
    acc = _make_account(storage, "R2")
    txn = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    assert txn.needs_resolution == 0


@pytest.mark.unit
def test_is_resolved_combinations(storage: Storage) -> None:
    acc = _make_account(storage, "R3")
    a = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    b = create_txn(TxnCreate(date="2024-01-02", to_account=acc.id, amount_cents=100), storage)
    assert is_resolved(a) is False

    a.resolved_txn_id = b.id
    assert is_resolved(a) is True
    a.resolved_txn_id = None

    a.resolution_note = "forgiven"
    assert is_resolved(a) is True

    a.resolved_txn_id = b.id
    assert is_resolved(a) is True


@pytest.mark.unit
def test_set_needs_resolution_toggle(storage: Storage) -> None:
    acc = _make_account(storage, "R4")
    txn = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    updated = set_needs_resolution(txn.id, True, storage)
    assert updated.needs_resolution == 1
    updated = set_needs_resolution(txn.id, False, storage)
    assert updated.needs_resolution == 0


@pytest.mark.unit
def test_set_needs_resolution_missing_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        set_needs_resolution(9999, True, storage)


@pytest.mark.unit
def test_resolve_txn_with_pair(storage: Storage) -> None:
    acc = _make_account(storage, "R5")
    a = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    b = create_txn(TxnCreate(date="2024-01-02", to_account=acc.id, amount_cents=100), storage)
    resolved = resolve_txn(a.id, storage, resolved_txn_id=b.id)
    assert resolved.resolved_txn_id == b.id
    assert is_resolved(resolved) is True


@pytest.mark.unit
def test_resolve_txn_with_note_only(storage: Storage) -> None:
    acc = _make_account(storage, "R6")
    a = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    resolved = resolve_txn(a.id, storage, resolution_note="forgiven")
    assert resolved.resolution_note == "forgiven"
    assert is_resolved(resolved) is True


@pytest.mark.unit
def test_resolve_txn_requires_at_least_one(storage: Storage) -> None:
    acc = _make_account(storage, "R7")
    a = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    with pytest.raises(ValueError, match="at least one"):
        resolve_txn(a.id, storage)


@pytest.mark.unit
def test_resolve_txn_rejects_self_reference(storage: Storage) -> None:
    acc = _make_account(storage, "R8")
    a = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    with pytest.raises(ValueError, match="own pair"):
        resolve_txn(a.id, storage, resolved_txn_id=a.id)


@pytest.mark.unit
def test_resolve_txn_rejects_missing_pair(storage: Storage) -> None:
    acc = _make_account(storage, "R9")
    a = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    with pytest.raises(ValueError, match="not found"):
        resolve_txn(a.id, storage, resolved_txn_id=9999)


@pytest.mark.unit
def test_resolve_txn_missing_txn_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        resolve_txn(9999, storage, resolution_note="x")


@pytest.mark.unit
def test_unresolve_txn_clears_fields(storage: Storage) -> None:
    acc = _make_account(storage, "R10")
    a = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    b = create_txn(TxnCreate(date="2024-01-02", to_account=acc.id, amount_cents=100), storage)
    resolve_txn(a.id, storage, resolved_txn_id=b.id, resolution_note="note")
    cleared = unresolve_txn(a.id, storage)
    assert cleared.resolved_txn_id is None
    assert cleared.resolution_note is None
    assert is_resolved(cleared) is False


@pytest.mark.unit
def test_unresolve_txn_missing_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        unresolve_txn(9999, storage)


@pytest.mark.unit
def test_delete_txn_clears_dangling_resolved_txn_id(storage: Storage) -> None:
    acc = _make_account(storage, "R11")
    a = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    b = create_txn(TxnCreate(date="2024-01-02", to_account=acc.id, amount_cents=100), storage)
    resolve_txn(a.id, storage, resolved_txn_id=b.id)

    delete_txn(b.id, storage)

    a = require_txn(a.id, storage)
    assert a.resolved_txn_id is None


@pytest.mark.unit
def test_search_txns_matches_comment_category_date(storage: Storage) -> None:
    acc = _make_account(storage, "R12")
    a = create_txn(
        TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100, comment="Rent"),
        storage,
    )
    create_txn(
        TxnCreate(date="2024-02-01", to_account=acc.id, amount_cents=200, comment="Groceries"),
        storage,
    )
    results = search_txns("Rent", 9999, storage)
    assert [t.id for t in results] == [a.id]


@pytest.mark.unit
def test_search_txns_excludes_self(storage: Storage) -> None:
    acc = _make_account(storage, "R13")
    a = create_txn(
        TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100, comment="Rent"),
        storage,
    )
    results = search_txns("Rent", a.id, storage)
    assert results == []


@pytest.mark.unit
def test_search_txns_blank_query_returns_recent(storage: Storage) -> None:
    acc = _make_account(storage, "R14")
    a = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    b = create_txn(TxnCreate(date="2024-02-01", to_account=acc.id, amount_cents=100), storage)
    results = search_txns("", 9999, storage)
    ids = [t.id for t in results]
    assert a.id in ids
    assert b.id in ids


@pytest.mark.unit
def test_add_txn_note_and_list(storage: Storage) -> None:
    acc = _make_account(storage, "N1")
    txn = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    note = add_txn_note(txn.id, "First note", storage)
    assert note.id is not None
    assert note.text == "First note"

    notes = list_txn_notes(txn.id, storage)
    assert [n.text for n in notes] == ["First note"]


@pytest.mark.unit
def test_add_txn_note_orders_newest_first(storage: Storage) -> None:
    acc = _make_account(storage, "N2")
    txn = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    first = add_txn_note(txn.id, "Primeira", storage)
    second = add_txn_note(txn.id, "Segunda", storage)

    notes = list_txn_notes(txn.id, storage)
    assert [n.id for n in notes] == [second.id, first.id]


@pytest.mark.unit
def test_add_txn_note_rejects_blank_text(storage: Storage) -> None:
    acc = _make_account(storage, "N3")
    txn = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    with pytest.raises(ValueError, match="required"):
        add_txn_note(txn.id, "   ", storage)


@pytest.mark.unit
def test_add_txn_note_missing_txn_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        add_txn_note(9999, "nota", storage)


@pytest.mark.unit
def test_delete_txn_note_removes_it(storage: Storage) -> None:
    acc = _make_account(storage, "N4")
    txn = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    note = add_txn_note(txn.id, "To remove", storage)

    delete_txn_note(note.id, storage)

    assert list_txn_notes(txn.id, storage) == []


@pytest.mark.unit
def test_delete_txn_note_missing_raises(storage: Storage) -> None:
    with pytest.raises(ValueError, match="not found"):
        delete_txn_note(9999, storage)


@pytest.mark.unit
def test_delete_txn_cascades_notes(storage: Storage) -> None:
    acc = _make_account(storage, "N5")
    txn = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    add_txn_note(txn.id, "Nota", storage)

    delete_txn(txn.id, storage)

    assert list_txn_notes(txn.id, storage) == []


@pytest.mark.unit
def test_txn_note_counts_groups_by_txn(storage: Storage) -> None:
    acc = _make_account(storage, "N6")
    a = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    b = create_txn(TxnCreate(date="2024-01-02", to_account=acc.id, amount_cents=100), storage)
    add_txn_note(a.id, "n1", storage)
    add_txn_note(a.id, "n2", storage)
    add_txn_note(b.id, "n1", storage)

    counts = txn_note_counts(storage)
    assert counts == {a.id: 2, b.id: 1}


@pytest.mark.unit
def test_txn_note_counts_without_notes(storage: Storage) -> None:
    assert txn_note_counts(storage) == {}


@pytest.mark.unit
def test_txn_note_counts_skips_txns_without_notes(storage: Storage) -> None:
    acc = _make_account(storage, "N7")
    a = create_txn(TxnCreate(date="2024-01-01", to_account=acc.id, amount_cents=100), storage)
    create_txn(TxnCreate(date="2024-01-02", to_account=acc.id, amount_cents=100), storage)
    add_txn_note(a.id, "n1", storage)

    counts = txn_note_counts(storage)
    assert counts == {a.id: 1}


@pytest.mark.unit
def test_update_txn_account_moves_the_amount(storage: Storage) -> None:
    wrong, right = _make_account(storage, "W", 100_00), _make_account(storage, "R", 100_00)
    data = TxnCreate(date="2024-06-01", from_account=wrong.id, amount_cents=50_00)
    txn = create_txn(data, storage)
    update_txn(txn.id, TxnUpdate(from_account=right.id), storage)
    assert balance(wrong.id, storage) == 100_00
    assert balance(right.id, storage) == 50_00


@pytest.mark.unit
def test_update_txn_can_swap_its_accounts(storage: Storage) -> None:
    acc = _make_account(storage, "S")
    txn = create_txn(TxnCreate(date="2024-06-01", from_account=acc.id, amount_cents=1), storage)
    txn = update_txn(txn.id, TxnUpdate(from_account=None, to_account=acc.id), storage)
    assert (txn.from_account, txn.to_account) == (None, acc.id)


@pytest.mark.unit
def test_update_txn_refuses_no_account_or_a_missing_one(storage: Storage) -> None:
    acc = _make_account(storage, "N")
    txn = create_txn(TxnCreate(date="2024-06-01", from_account=acc.id, amount_cents=1), storage)
    with pytest.raises(DomainError, match="at least one"):
        update_txn(txn.id, TxnUpdate(from_account=None), storage)
    with pytest.raises(NotFoundError):
        update_txn(txn.id, TxnUpdate(to_account=9999), storage)
    assert require_txn(txn.id, storage) == txn


@pytest.mark.unit
def test_update_txn_without_accounts_can_change_the_rest(storage: Storage) -> None:
    # A rule without accounts posts such entries.
    txn = storage.txns.save(Txn(date="2024-06-01", amount_cents=1))
    assert update_txn(txn.id, TxnUpdate(comment="X"), storage).comment == "X"


@pytest.mark.unit
def test_list_txns_ignores_blank_filters(storage: Storage) -> None:
    storage.txns.save(Txn(date="2024-06-01", amount_cents=1))
    assert list_txns(storage, TxnFilter(date_from="", text=" ", category="")).total == 1


@pytest.mark.unit
def test_list_categories_includes_those_of_rules(storage: Storage) -> None:
    storage.txns.save(Txn(date="2024-06-01", amount_cents=1, category="Food"))
    rule = RecurringRule(kind="fixed", description="R", amount_cents=1, category="Housing")
    storage.recurring_rules.save(rule)
    storage.recurring_rules.save(rule.model_copy(update={"category": None}))
    assert list_categories(storage) == ["Food", "Housing"]
