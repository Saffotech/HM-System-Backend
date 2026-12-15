"""Pure checks for IPD patient billing history totals and filters."""
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from Services.ipd_service import (
    _align_open_bills_with_charges,
    filter_billing_history_rows,
    summarize_admission_bills,
)


def _bill(status="final", payment_status="pending", grand=1000, paid=0, balance=1000):
    return SimpleNamespace(
        status=status,
        payment_status=payment_status,
        grand_total=grand,
        paid_amount=paid,
        balance_due=balance,
    )


def _claim(status="pending", claimed=6000, approved=0, received=0):
    return SimpleNamespace(
        claim_status=status,
        claimed_amount=claimed,
        approved_amount=approved,
        insurance_payments=[{"amount": received}] if received else [],
    )


def test_summary_uses_final_bills_only_and_ignores_void():
    bills = [
        _bill(grand=5000, paid=2000, balance=3000, payment_status="partial"),
        _bill(status="void", grand=9000, paid=9000, balance=0, payment_status="paid"),
        _bill(status="draft", grand=100, paid=0, balance=100),
    ]
    summary = summarize_admission_bills(bills, None)
    assert summary["total_bill"] == 5000
    assert summary["total_paid"] == 2000
    assert summary["outstanding"] == 3000
    assert summary["insurance_covered"] == 0
    assert summary["patient_payable"] == 5000


def test_pending_claim_does_not_reduce_patient_payable():
    summary = summarize_admission_bills(
        [_bill(grand=10500, paid=4500, balance=6000, payment_status="partial")],
        _claim(status="pending", claimed=6000, approved=5000),
    )
    assert summary["insurance_covered"] == 0
    assert summary["insurance_claimed"] == 6000
    assert summary["patient_payable"] == 10500


def test_approved_claim_is_capped_at_the_bill():
    summary = summarize_admission_bills(
        [_bill(grand=10500, paid=4500, balance=1000, payment_status="partial")],
        _claim(status="approved", claimed=6000, approved=5000, received=5000),
    )
    assert summary["total_bill"] == 10500
    assert summary["insurance_covered"] == 5000
    assert summary["patient_payable"] == 5500
    assert summary["total_paid"] == 4500
    assert summary["outstanding"] == 1000
    assert summary["insurance_received"] == 5000


def test_multiple_invoices_sum_bill_headers_not_line_items():
    bills = [
        _bill(grand=3000, paid=3000, balance=0, payment_status="paid"),
        _bill(grand=2000, paid=0, balance=2000),
    ]
    summary = summarize_admission_bills(bills, None)
    assert summary["total_bill"] == 5000
    assert summary["outstanding"] == 2000


class _IdentityBag:
    """Stand-in for a SQLAlchemy identity set. ORM rows are hashable; fixtures are not."""

    def __init__(self):
        self._items = []

    def add(self, item):
        if item not in self._items:
            self._items.append(item)

    def __bool__(self):
        return bool(self._items)


def _session():
    db = SimpleNamespace(
        new=_IdentityBag(),
        dirty=_IdentityBag(),
        deleted=_IdentityBag(),
        committed=False,
        refreshed=[],
    )
    db.commit = lambda: setattr(db, "committed", True)
    db.refresh = lambda bill: db.refreshed.append(bill.id)
    return db


def test_history_sync_commits_when_open_bill_grows(monkeypatch):
    def sync(db, bill):
        if bill.id == 1:
            db.dirty.add(bill)
            bill.grand_total = 6300

    monkeypatch.setattr("Services.ipd_service._sync_open_bill_to_live_charges", sync)
    db = _session()
    bills = [SimpleNamespace(id=1, grand_total=3665), SimpleNamespace(id=2, grand_total=100)]
    _align_open_bills_with_charges(db, bills)
    assert bills[0].grand_total == 6300
    assert db.committed is True
    assert db.refreshed == [1, 2]


def test_history_sync_does_not_commit_when_charges_are_unchanged(monkeypatch):
    monkeypatch.setattr(
        "Services.ipd_service._sync_open_bill_to_live_charges",
        lambda db, bill: None,
    )
    db = _session()
    _align_open_bills_with_charges(db, [SimpleNamespace(id=1, grand_total=3665)])
    assert db.committed is False
    assert db.refreshed == []


def test_filters_do_not_need_the_summary_and_reject_bad_input():
    rows = [
        {"record_type": "bill", "status": "Paid", "occurred_at": "2026-12-11T10:00:00+05:30",
         "bill_number": "IPD-BILL-00041", "receipt_no": None, "description": "IPD invoice", "reference": None},
        {"record_type": "payment", "status": "Received", "occurred_at": "2026-12-10T10:00:00+05:30",
         "bill_number": "IPD-BILL-00041", "receipt_no": "IPD-RCPT-00007", "description": "upi", "reference": "UPI1"},
    ]
    found = filter_billing_history_rows(rows, search="rcpt-00007")
    assert len(found) == 1
    assert found[0]["record_type"] == "payment"
    ranged = filter_billing_history_rows(rows, from_date="2026-12-11", to_date="2026-12-11", record_type="bill")
    assert len(ranged) == 1
    with pytest.raises(HTTPException):
        filter_billing_history_rows(rows, record_type="refund")
    with pytest.raises(HTTPException):
        filter_billing_history_rows(rows, from_date="2026-12-12", to_date="2026-12-01")
