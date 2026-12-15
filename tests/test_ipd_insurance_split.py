"""Confirmed insurance cover ignores estimates and policy limits."""
import pytest
from fastapi import HTTPException

from Services.ipd_insurance_split import (
    allocate_approval,
    allocate_receipts,
    coverage_limit,
    duplicate_insurance_payment,
    insurance_split,
    invoice_settlement,
)


def _confirmed(**overrides):
    values = dict(
        bill_total=100_000,
        approved=80_000,
        estimate=150_000,
        claimed=200_000,
        patient_paid=0,
        claim_status="approved",
        insurance_received=0,
    )
    values.update(overrides)
    return insurance_split(
        values.pop("bill_total"),
        **values,
    )


def test_estimate_and_policy_do_not_cover_when_approval_is_zero():
    split = _confirmed(approved=0, claim_status="pending")
    assert split["insurance_share"] == 0
    assert split["patient_share"] == 100_000
    assert split["responsibility_provisional"] is True
    assert coverage_limit(0, 150_000, 200_000, claim_status="pending") == (0.0, None)


def test_rejected_claim_does_not_use_estimate_or_stored_approval():
    split = _confirmed(claim_status="rejected", approved=80_000)
    assert split["insurance_share"] == 0
    assert split["coverage_source"] is None


def test_explicit_zero_approval():
    split = _confirmed(approved=0, claim_status="approved")
    assert split["insurance_share"] == 0
    assert split["coverage_source"] is None


def test_changing_estimate_does_not_change_confirmed_cover():
    first = _confirmed(estimate=150_000)
    second = _confirmed(estimate=10)
    assert first["insurance_share"] == second["insurance_share"] == 80_000
    assert first["patient_share"] == 20_000


def test_acceptance_installments_and_full_hospital_total():
    start = _confirmed()
    assert start["bill_total"] == 100_000
    assert start["insurance_share"] == 80_000
    assert start["insurance_outstanding"] == 80_000
    assert start["patient_balance"] == 20_000
    assert start["hospital_outstanding"] == 100_000

    after_patient = _confirmed(patient_paid=20_000)
    assert after_patient["patient_balance"] == 0
    assert after_patient["insurance_outstanding"] == 80_000
    assert after_patient["hospital_outstanding"] == 80_000

    after_first = _confirmed(patient_paid=20_000, insurance_received=30_000)
    assert after_first["insurance_received"] == 30_000
    assert after_first["insurance_outstanding"] == 50_000
    assert after_first["hospital_outstanding"] == 50_000

    settled = _confirmed(patient_paid=20_000, insurance_received=80_000)
    assert settled["insurance_outstanding"] == 0
    assert settled["patient_balance"] == 0
    assert settled["hospital_outstanding"] == 0

    invoice = invoice_settlement(100_000, 20_000, 80_000, 80_000)
    assert invoice["grand_total"] == 100_000
    assert invoice["balance_due"] == 0
    assert invoice["payment_status"] == "paid"


def test_approved_without_receipt_is_not_settled():
    invoice = invoice_settlement(100_000, 20_000, 80_000, 0)
    assert invoice["patient_outstanding"] == 0
    assert invoice["insurance_outstanding"] == 80_000
    assert invoice["payment_status"] == "partial"
    assert invoice["grand_total"] == 100_000


def test_approval_is_not_applied_twice_across_invoices():
    allocs = allocate_approval([50_000, 50_000], 80_000)
    assert allocs == [50_000, 30_000]
    assert sum(allocs) == 80_000
    receipts = allocate_receipts(allocs, 30_000)
    assert receipts == [30_000, 0]
    second = invoice_settlement(50_000, 0, allocs[1], receipts[1])
    assert second["patient_outstanding"] == 20_000
    assert second["insurance_outstanding"] == 30_000


def test_overpayment_and_duplicate_installments():
    split = _confirmed(insurance_received=90_000)
    assert split["insurance_outstanding"] == 0
    assert split["insurance_overpayment"] == 10_000
    entry = {
        "amount": 30_000,
        "reference": "UTR1",
        "paid_at": "2026-01-01T00:00:00+05:30",
        "idempotency_key": "pay-1",
    }
    assert duplicate_insurance_payment([entry], dict(entry)) is True
    assert duplicate_insurance_payment([entry], {**entry, "idempotency_key": "pay-2", "reference": "UTR2"}) is False


def test_invalid_amount_rejected_by_schema():
    from pydantic import ValidationError
    from Schemas.ipd_schema import IpdInsurancePaymentIn

    with pytest.raises(ValidationError):
        IpdInsurancePaymentIn(amount=0)
    with pytest.raises(ValidationError):
        IpdInsurancePaymentIn(amount=-5)


def test_add_payment_rejects_unapproved_and_over_cap():
    from types import SimpleNamespace
    from Services import ipd_insurance_service as svc

    claim = SimpleNamespace(id=1, claim_status="pending", admission_id=1)
    payload = SimpleNamespace(
        amount=10,
        paid_at="2026-01-01",
        reference="UTR",
        notes=None,
        mode="neft",
        idempotency_key="k1",
    )

    class _Query:
        def filter(self, *args, **kwargs):
            return self

        def with_for_update(self):
            return self

        def one(self):
            return SimpleNamespace(
                id=1,
                claim_status="pending",
                admission_id=1,
                approved_amount=0,
                insurance_payments=[],
                patient_payments=[],
            )

    class _Db:
        def query(self, model):
            return _Query()

        def commit(self):
            raise AssertionError("rejected payment must not commit")

    with pytest.raises(HTTPException) as exc:
        svc.add_payment(_Db(), claim, payload, kind="insurance", recorded_by=4)
    assert exc.value.status_code == 400
