"""Cashless insurance split: what the insurer covers and what the patient owes.

Pure functions only, so billing, discharge, and payment history share one rule.

Confirmed cover is the approved amount on an approved, partially approved, or
settled claim. Estimate and policy coverage never become cover. An approved
amount of zero stays zero.
"""
from __future__ import annotations

from typing import Optional

COVERING_CLAIM_STATUSES = frozenset({"approved", "settled", "partially_approved"})


def _money(value) -> float:
    try:
        return round(float(value or 0), 2)
    except (TypeError, ValueError):
        return 0.0


def coverage_limit(
    approved,
    estimate=None,
    claimed=None,
    *,
    claim_status: Optional[str] = None,
) -> tuple[float, Optional[str]]:
    """Confirmed cover. `estimate` and `claimed` are ignored.

    Cover applies only when claim_status is approved, partially approved, or
    settled. Missing or other statuses, including pending and rejected, cover
    nothing even if an amount was stored.
    """
    del estimate, claimed
    status = (claim_status or "").strip().lower()
    if status not in COVERING_CLAIM_STATUSES:
        return 0.0, None
    amount = _money(approved)
    if amount > 0:
        return amount, "approved"
    return 0.0, None


def insurance_split(
    bill_total,
    *,
    approved=0,
    estimate=None,
    claimed=0,
    patient_paid=0,
    claim_status: Optional[str] = None,
    insurance_received=0,
) -> dict:
    """Insurer share is min(bill, approved cover). The patient owes the rest.

    `estimate` and `claimed` do not change the result. They stay in the
    signature so existing callers keep working.
    """
    del estimate, claimed
    bill = max(_money(bill_total), 0.0)
    limit, source = coverage_limit(approved, claim_status=claim_status)
    insurance_share = round(min(bill, limit), 2)
    patient_share = round(max(bill - insurance_share, 0.0), 2)
    paid = max(_money(patient_paid), 0.0)
    received = max(_money(insurance_received), 0.0)
    received_applied = round(min(received, insurance_share), 2)
    patient_balance = round(max(patient_share - paid, 0.0), 2)
    insurance_outstanding = round(max(insurance_share - received_applied, 0.0), 2)
    return {
        "bill_total": bill,
        "coverage_limit": limit,
        "coverage_source": source,
        "insurance_share": insurance_share,
        "patient_share": patient_share,
        "patient_paid": paid,
        "patient_balance": patient_balance,
        "insurance_received": received_applied,
        "insurance_outstanding": insurance_outstanding,
        "insurance_overpayment": round(max(received - insurance_share, 0.0), 2),
        "patient_overpayment": round(max(paid - patient_share, 0.0), 2),
        "hospital_outstanding": round(patient_balance + insurance_outstanding, 2),
        "responsibility_provisional": source is None,
    }


def allocate_approval(bill_totals: list[float], approved: float) -> list[float]:
    """Give each invoice approved cover in order, without reusing the same amount."""
    remaining = max(_money(approved), 0.0)
    allocated: list[float] = []
    for total in bill_totals:
        take = round(min(max(_money(total), 0.0), remaining), 2)
        allocated.append(take)
        remaining = round(remaining - take, 2)
    return allocated


def allocate_receipts(allocations: list[float], received: float) -> list[float]:
    """Apply insurance receipts to allocations in the same order, once each."""
    remaining = max(_money(received), 0.0)
    applied: list[float] = []
    for allocation in allocations:
        take = round(min(max(_money(allocation), 0.0), remaining), 2)
        applied.append(take)
        remaining = round(remaining - take, 2)
    return applied


def invoice_settlement(
    grand,
    paid,
    insurance_alloc,
    insurance_received,
) -> dict:
    """Full hospital total stays `grand`. Cover is a payer split, not a discount."""
    total = max(_money(grand), 0.0)
    patient_paid = max(_money(paid), 0.0)
    alloc = round(min(max(_money(insurance_alloc), 0.0), total), 2)
    received = max(_money(insurance_received), 0.0)
    received_applied = round(min(received, alloc), 2)
    patient_payable = round(max(total - alloc, 0.0), 2)
    patient_outstanding = round(max(patient_payable - patient_paid, 0.0), 2)
    insurance_outstanding = round(max(alloc - received_applied, 0.0), 2)
    balance_due = round(patient_outstanding + insurance_outstanding, 2)
    if total <= 0.009 or balance_due <= 0.009:
        status = "paid" if total > 0.009 or patient_paid > 0 or received_applied > 0 else "pending"
        if total <= 0.009:
            status = "paid"
    elif patient_paid > 0.009 or received_applied > 0.009:
        status = "partial"
    else:
        status = "pending"
    return {
        "grand_total": total,
        "insurance_alloc": alloc,
        "patient_payable": patient_payable,
        "patient_outstanding": patient_outstanding,
        "insurance_outstanding": insurance_outstanding,
        "insurance_overpayment": round(max(received - alloc, 0.0), 2),
        "patient_overpayment": round(max(patient_paid - patient_payable, 0.0), 2),
        "balance_due": balance_due,
        "payment_status": status,
    }


def coverage_status(insurance_share, insurer_received) -> str:
    """paid, partly_paid, or pending — based on money actually received from the insurer."""
    share = _money(insurance_share)
    received = max(_money(insurer_received), 0.0)
    if share > 0 and received >= share - 0.01:
        return "paid"
    if received > 0.009:
        return "partly_paid"
    return "pending"


def duplicate_insurance_payment(payments: list, entry: dict) -> bool:
    """True when this installment was already stored."""
    key = (entry.get("idempotency_key") or "").strip()
    reference = (entry.get("reference") or "").strip()
    amount = _money(entry.get("amount"))
    paid_at = (entry.get("paid_at") or "").strip()
    for row in payments or []:
        if not isinstance(row, dict):
            continue
        existing_key = (row.get("idempotency_key") or "").strip()
        if key and existing_key and key == existing_key:
            return True
        if (
            reference
            and reference == (row.get("reference") or "").strip()
            and abs(_money(row.get("amount")) - amount) <= 0.009
            and paid_at
            and paid_at == (row.get("paid_at") or "").strip()
        ):
            return True
    return False
