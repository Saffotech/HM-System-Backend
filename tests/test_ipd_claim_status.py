"""Claim status is decided by the server from the approved amount."""
import pytest
from fastapi import HTTPException

from Services.ipd_insurance_service import resolve_claim_status_update


def test_positive_amount_approves_a_pending_claim():
    result = resolve_claim_status_update(
        current_status="pending",
        approved_amount=80000,
        insurance_received=0,
        approved_amount_sent=True,
    )
    assert result["claim_status"] == "approved"
    assert result["approved_amount"] == 80000


def test_zero_amount_returns_unpaid_approval_to_pending():
    result = resolve_claim_status_update(
        current_status="approved",
        approved_amount=0,
        insurance_received=0,
        approved_amount_sent=True,
    )
    assert result["claim_status"] == "pending"


def test_zero_amount_cannot_drop_below_receipts():
    with pytest.raises(HTTPException):
        resolve_claim_status_update(
            current_status="approved",
            approved_amount=0,
            insurance_received=30000,
            approved_amount_sent=True,
        )


def test_reject_pending_requires_a_reason_and_clears_cover():
    with pytest.raises(HTTPException):
        resolve_claim_status_update(
            current_status="pending",
            approved_amount=0,
            insurance_received=0,
            reject=True,
        )
    result = resolve_claim_status_update(
        current_status="pending",
        approved_amount=500,
        insurance_received=0,
        reject=True,
        rejection_reason="Not eligible",
    )
    assert result["claim_status"] == "rejected"
    assert result["approved_amount"] == 0.0
    assert result["rejection_reason"] == "Not eligible"


def test_approved_claim_cannot_be_rejected_directly():
    with pytest.raises(HTTPException) as exc:
        resolve_claim_status_update(
            current_status="approved",
            approved_amount=80000,
            insurance_received=0,
            reject=True,
            rejection_reason="Changed mind",
        )
    assert exc.value.status_code == 400


def test_rejected_claim_stays_rejected_until_reopened():
    stayed = resolve_claim_status_update(
        current_status="rejected",
        approved_amount=0,
        insurance_received=0,
    )
    assert stayed["claim_status"] == "rejected"
    with pytest.raises(HTTPException):
        resolve_claim_status_update(
            current_status="rejected",
            approved_amount=80000,
            insurance_received=0,
            approved_amount_sent=True,
        )
    reopened = resolve_claim_status_update(
        current_status="rejected",
        approved_amount=80000,
        insurance_received=0,
        reopen=True,
        approved_amount_sent=True,
    )
    assert reopened["claim_status"] == "approved"
