"""Authoritative pricing rules that do not need a database."""
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from Services.ipd_billing_service import merge_daily_transactions, rollup_charge_heads
from Services.opd_service import _consultation_fee_for_generated_bill
from Services.opd_settings_service import resolve_visit_fees


def _pricing(**overrides):
    base = dict(consultation_enabled=True, allow_manual_price_entry=False)
    base.update(overrides)
    return SimpleNamespace(**base)


def test_partial_payment_does_not_remove_consultation():
    fee = _consultation_fee_for_generated_bill(
        _pricing(),
        requested=800,
        resolved=800,
        include_consultation=None,
        allow_exclude=False,
        allow_manual_price=False,
    )
    assert fee == 800


def test_unauthorized_consultation_exclusion_is_rejected():
    with pytest.raises(HTTPException) as exc:
        _consultation_fee_for_generated_bill(
            _pricing(),
            requested=800,
            resolved=800,
            include_consultation=False,
            allow_exclude=False,
            allow_manual_price=False,
        )
    assert exc.value.status_code == 403


def test_authorized_consultation_exclusion():
    fee = _consultation_fee_for_generated_bill(
        _pricing(),
        requested=800,
        resolved=800,
        include_consultation=False,
        allow_exclude=True,
        allow_manual_price=False,
    )
    assert fee == 0


def test_consultation_disabled_stays_zero():
    fee = _consultation_fee_for_generated_bill(
        _pricing(consultation_enabled=False),
        requested=800,
        resolved=800,
        include_consultation=True,
        allow_exclude=False,
        allow_manual_price=True,
    )
    assert fee == 0


def test_manual_price_uses_requested_fee_only_when_allowed():
    assert (
        _consultation_fee_for_generated_bill(
            _pricing(allow_manual_price_entry=True),
            requested=100,
            resolved=800,
            include_consultation=True,
            allow_exclude=True,
            allow_manual_price=True,
        )
        == 100
    )
    assert (
        _consultation_fee_for_generated_bill(
            _pricing(allow_manual_price_entry=True),
            requested=100,
            resolved=800,
            include_consultation=None,
            allow_exclude=False,
            allow_manual_price=False,
        )
        == 800
    )


def test_saved_room_head_cannot_zero_automatic_room():
    auto = [
        {
            "id": "auto-room",
            "category": "room",
            "source": "bed",
            "amount": 2000,
            "charge_date": "2026-12-01",
        }
    ]
    heads = rollup_charge_heads(
        auto,
        [{"id": "room", "charge_category": "room", "amount": 0, "label": "Room Charges"}],
    )
    room = next(h for h in heads if h["id"] == "room")
    assert room["amount"] == 2000


def test_manual_daily_room_does_not_drop_automatic_room():
    admission = SimpleNamespace(id=1, patient_id=2)
    auto = [
        {
            "id": "auto-room",
            "category": "room",
            "source": "bed",
            "amount": 1500,
            "charge_date": "2026-12-01",
            "admission_id": 1,
            "patient_id": 2,
        }
    ]
    stored = [
        {
            "id": "manual-1",
            "source": "manual",
            "charge_category": "room",
            "head": "Extra room",
            "item_name": "Attendant cot",
            "quantity": 1,
            "amount": 0,
            "charge_date": "2026-12-01",
        }
    ]
    merged = merge_daily_transactions(auto, stored, admission)
    amounts = [row["amount"] for row in merged if row["category"] == "room"]
    assert 1500 in amounts


def test_zero_registration_fee_is_not_a_waiver_unless_authorized():
    pricing = SimpleNamespace(
        registration_fee=200,
        consultation_enabled=False,
        gst_percent=5,
        consultation_fee=500,
    )
    reg, _, _ = resolve_visit_fees(
        pricing, doctor_id=1, department_id=1, registration_fee=0
    )
    assert reg == 200
    waived, _, _ = resolve_visit_fees(
        pricing,
        doctor_id=1,
        department_id=1,
        registration_fee=0,
        allow_registration_waiver=True,
    )
    assert waived == 0


def test_discount_head_is_still_accepted():
    heads = rollup_charge_heads(
        [],
        [{"id": "discount", "charge_category": "discount", "amount": 100, "label": "Discount"}],
    )
    discount = next(h for h in heads if h["id"] == "discount")
    assert discount["amount"] == 100
