"""IPD insurance claims — create on admit, list/detail/update for FE screens."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from Models.ipd import IpdAdmission, IpdInsuranceClaim
from Models.patient import Patient
from Schemas.ipd_schema import (
    IpdAdmitInsuranceIn,
    IpdInsuranceClaimUpdate,
    IpdInsurancePaymentIn,
)
from Services import ipd_helpers as h
from Services import opd_settings_service
from Services.doctor_helpers import format_patient_age_label, patient_age
from sqlalchemy.orm.attributes import flag_modified

from Services.ipd_insurance_split import duplicate_insurance_payment, insurance_split

IST = ZoneInfo("Asia/Kolkata")


def _now() -> datetime:
    return datetime.now(IST)


def _iso(dt: Optional[datetime]) -> Optional[str]:
    if not dt:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST)
    return dt.astimezone(IST).isoformat()


def coverage_label(claim_type: str) -> str:
    if claim_type == "cashless":
        return "Cashless Insurance"
    return "Copay"


def payment_type_from_claim_type(claim_type: str) -> str:
    if claim_type == "cashless":
        return "insurance_cashless"
    return "insurance_copay"


def resolve_admit_payment(
    payment_mode: Optional[str],
    self_pay_method: Optional[str],
    insurance: Optional[IpdAdmitInsuranceIn],
) -> tuple[str, Optional[str]]:
    """Returns (payment_type, self_pay_method)."""
    mode = (payment_mode or "self").strip().lower()
    if mode == "insurance":
        if not insurance:
            raise HTTPException(
                status_code=400,
                detail="insurance details are required when payment_mode is insurance",
            )
        return payment_type_from_claim_type(insurance.claim_type), None
    return "self", (self_pay_method or None)


def create_claim_for_admission(
    db: Session,
    *,
    admission: IpdAdmission,
    insurance: IpdAdmitInsuranceIn,
    created_by: Optional[int],
) -> IpdInsuranceClaim:
    claim = IpdInsuranceClaim(
        admission_id=admission.id,
        patient_id=admission.patient_id,
        claim_type=insurance.claim_type,
        insurer=insurance.insurer.strip(),
        policy_no=insurance.policy_no.strip(),
        policy_holder=insurance.policy_holder.strip(),
        relationship=insurance.relationship.strip(),
        member_id=(insurance.member_id or "").strip() or None,
        claimed_amount=float(insurance.claimed_amount or 0),
        estimate_amount=(
            float(insurance.estimate_amount)
            if insurance.estimate_amount is not None
            else None
        ),
        approved_amount=0.0,
        policy_status="Active",
        claim_status="pending",
        insurance_payments=[],
        patient_payments=[],
        created_by=created_by,
    )
    db.add(claim)

    patient = db.query(Patient).filter(Patient.id == admission.patient_id).first()
    if patient:
        patient.insurance_policy_no = claim.policy_no

    return claim


def _age_gender(patient: Optional[Patient]) -> str:
    if not patient:
        return "—"
    age_label = format_patient_age_label(patient.date_of_birth)
    if not age_label:
        years = patient_age(patient.date_of_birth)
        age_label = f"{years}y" if years is not None else "—"
    gender = (patient.gender or "").strip()
    if gender and age_label != "—":
        return f"{age_label} / {gender}"
    if gender:
        return gender
    return age_label


def _status_label(claim: IpdInsuranceClaim) -> str:
    status = (claim.claim_status or "pending").replace("_", " ")
    created = _iso(claim.created_at) or ""
    day = ""
    if claim.created_at:
        day = claim.created_at.astimezone(IST).strftime("%d %b %Y")
    return f"{status} · {day}".strip(" ·") if day else status


def _ward_room(admission: Optional[IpdAdmission]) -> str:
    if not admission:
        return "—"
    parts = [admission.ward_name, admission.bed_number]
    return " / ".join(p for p in parts if p) or "—"


def _live_charge_subtotal(db: Session, admission_id: int) -> float:
    """GST-inclusive total, the same figure discharge review shows."""
    try:
        from Services.ipd_service import build_bill_preview

        preview = build_bill_preview(db, admission_id)
        return round(float(preview.grand_total or 0), 2)
    except Exception:
        return 0.0


def serialize_claim(
    db: Session,
    claim: IpdInsuranceClaim,
    *,
    admission: Optional[IpdAdmission] = None,
    patient: Optional[Patient] = None,
) -> dict[str, Any]:
    admission = admission or claim.admission
    if admission is None and claim.admission_id:
        admission = h.get_admission(db, claim.admission_id)
    patient = patient or (
        db.query(Patient).filter(Patient.id == claim.patient_id).first()
    )
    doctor_name = h.doctor_display(db, admission.doctor_id) if admission and admission.doctor_id else None
    if not doctor_name and admission:
        doctor_name = "—"

    net_bill = _live_charge_subtotal(db, admission.id) if admission else 0.0
    if admission and net_bill <= 0:
        for bill in admission.bills or []:
            if bill.status != "void":
                net_bill = max(net_bill, float(bill.grand_total or 0))

    patient_paid = sum(
        float(p.get("amount") or 0) for p in (claim.patient_payments or [])
    )
    ins_paid = sum(
        float(p.get("amount") or 0) for p in (claim.insurance_payments or [])
    )
    approved = float(claim.approved_amount or 0)
    claimed = float(claim.claimed_amount or 0)
    patient_responsibility = None

    split = None
    if claim.claim_type == "cashless":
        paid_on_bills = sum(
            float(b.paid_amount or 0)
            for b in ((admission.bills or []) if admission else [])
            if b.status != "void"
        )
        split = insurance_split(
            net_bill,
            approved=approved,
            claim_status=claim.claim_status,
            patient_paid=patient_paid + paid_on_bills,
            insurance_received=ins_paid,
        )
        if not split["responsibility_provisional"]:
            patient_responsibility = split["patient_share"]

    return {
        "id": claim.id,
        "claim_id": claim.id,
        "admission_id": claim.admission_id,
        "patient_id": claim.patient_id,
        "patient_uid": patient.patient_uid if patient else None,
        "uhid": patient.patient_uid if patient else None,
        "patient_name": (
            h.display_name(patient.first_name, patient.last_name) if patient else None
        ),
        "age_gender": _age_gender(patient),
        "phone": patient.phone if patient else None,
        "ipd_id": admission.admission_no if admission else None,
        "admission_no": admission.admission_no if admission else None,
        "admission_date": _iso(admission.admitted_at) if admission else None,
        "discharge_date": _iso(admission.discharged_at) if admission else "—",
        "doctor": doctor_name,
        "doctor_name": doctor_name,
        "ward_room": _ward_room(admission),
        "claim_type": claim.claim_type,
        "coverage": coverage_label(claim.claim_type),
        "coverage_type": claim.claim_type,
        "payment_type": payment_type_from_claim_type(claim.claim_type),
        "insurer": claim.insurer,
        "insurance_company": claim.insurer,
        "policy_no": claim.policy_no,
        "policyNo": claim.policy_no,
        "policy_holder": claim.policy_holder,
        "policyHolder": claim.policy_holder,
        "relationship": claim.relationship,
        "member_id": claim.member_id,
        "memberId": claim.member_id,
        "claimed": claimed,
        "claimed_amount": claimed,
        "claimedAmount": claimed,
        "estimate_amount": claim.estimate_amount,
        "estimateAmount": claim.estimate_amount,
        "approved": approved,
        "approved_amount": approved,
        "available_si": claim.available_si,
        "availableSi": claim.available_si,
        "policy_status": claim.policy_status,
        "policyStatus": claim.policy_status,
        "claim_status": claim.claim_status,
        "rejection_reason": claim.rejection_reason,
        "rejectionReason": claim.rejection_reason,
        "status_label": _status_label(claim),
        "claim_label": _status_label(claim),
        "net_bill": net_bill,
        "netBill": net_bill,
        "patient_responsibility": patient_responsibility,
        "patientResponsibility": patient_responsibility,
        "insurance_paid": ins_paid,
        "patient_paid": patient_paid,
        "bill_total": split["bill_total"] if split else None,
        "billTotal": split["bill_total"] if split else None,
        "coverage_source": split["coverage_source"] if split else None,
        "coverageSource": split["coverage_source"] if split else None,
        "insurance_share": split["insurance_share"] if split else None,
        "insuranceShare": split["insurance_share"] if split else None,
        "patient_share": split["patient_share"] if split else None,
        "patientShare": split["patient_share"] if split else None,
        "patient_paid_total": split["patient_paid"] if split else None,
        "patientPaidTotal": split["patient_paid"] if split else None,
        "patient_balance": split["patient_balance"] if split else None,
        "patientBalance": split["patient_balance"] if split else None,
        "insurance_outstanding": split["insurance_outstanding"] if split else None,
        "insuranceOutstanding": split["insurance_outstanding"] if split else None,
        "hospital_outstanding": split["hospital_outstanding"] if split else None,
        "hospitalOutstanding": split["hospital_outstanding"] if split else None,
        "responsibility_provisional": (
            split["responsibility_provisional"] if split else None
        ),
        "settlement_status": (
            "awaiting_approval"
            if split and split["responsibility_provisional"]
            else (
                "fully_settled"
                if split and split["insurance_outstanding"] <= 0.009 and split["insurance_share"] > 0
                else (
                    "partially_settled"
                    if split and split["insurance_received"] > 0.009
                    else "unpaid" if split and split["insurance_share"] > 0 else "not_applicable"
                )
            )
        ),
        "charges": [],
        "daily_charges": [],
        "dailyCharges": [],
        "responsibility_lines": [],
        "responsibilityLines": [],
        "insurance_payments": claim.insurance_payments or [],
        "insurancePayments": claim.insurance_payments or [],
        "patient_payments": claim.patient_payments or [],
        "patientPayments": claim.patient_payments or [],
        "created_at": _iso(claim.created_at),
        "createdLabel": (
            claim.created_at.astimezone(IST).strftime("%d %b %Y")
            if claim.created_at
            else None
        ),
        "admitted": (
            admission.admitted_at.astimezone(IST).strftime("%d %b %Y")
            if admission and admission.admitted_at
            else None
        ),
    }


def serialize_patient_bundle(
    db: Session,
    claim: IpdInsuranceClaim,
) -> dict[str, Any]:
    admission = claim.admission or h.get_admission(db, claim.admission_id)
    patient = db.query(Patient).filter(Patient.id == claim.patient_id).first()
    claim_out = serialize_claim(db, claim, admission=admission, patient=patient)
    patient_out = {
        "id": patient.patient_uid if patient else str(claim.patient_id),
        "patient_id": claim.patient_id,
        "admission_id": claim.admission_id,
        "admissionId": claim.admission_id,
        "claim_id": claim.id,
        "claimId": claim.id,
        "patient_name": claim_out.get("patient_name"),
        "patientName": claim_out.get("patient_name"),
        "age_gender": claim_out.get("age_gender"),
        "ageGender": claim_out.get("age_gender"),
        "phone": claim_out.get("phone") or "—",
        "uhid": claim_out.get("uhid"),
        "coverage": claim_out.get("coverage"),
        "insurer": claim.insurer,
        "policy_no": claim.policy_no,
        "policyNo": claim.policy_no,
        "available_si": claim.available_si,
        "availableSi": claim.available_si,
        "policy_status": claim.policy_status,
        "policyStatus": claim.policy_status,
        "registered_on": claim_out.get("createdLabel"),
        "registeredOn": claim_out.get("createdLabel"),
        "payment_type": claim_out.get("payment_type"),
    }
    return {"patient": patient_out, "claim": claim_out}


def _claim_query(db: Session):
    return db.query(IpdInsuranceClaim).options(
        joinedload(IpdInsuranceClaim.admission).joinedload(IpdAdmission.bills),
    )


def get_claim_by_id(db: Session, claim_id: int) -> IpdInsuranceClaim:
    claim = _claim_query(db).filter(IpdInsuranceClaim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Insurance claim not found")
    return claim


def resolve_claim_id(raw: str | int) -> int:
    text = str(raw).strip()
    if text.startswith("pending-"):
        # Legacy FE nav id — resolve via admission id
        try:
            admission_id = int(text.split("-", 1)[1])
        except (IndexError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="Insurance claim not found") from exc
        return admission_id  # caller must look up by admission when pending-
    try:
        return int(text)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Insurance claim not found") from exc


def get_claim_flexible(db: Session, claim_key: str | int) -> IpdInsuranceClaim:
    text = str(claim_key).strip()
    if text.startswith("pending-"):
        try:
            admission_id = int(text.split("-", 1)[1])
        except (IndexError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="Insurance claim not found") from exc
        claim = (
            _claim_query(db)
            .filter(IpdInsuranceClaim.admission_id == admission_id)
            .first()
        )
        if not claim:
            raise HTTPException(status_code=404, detail="Insurance claim not found")
        return claim
    return get_claim_by_id(db, resolve_claim_id(text))


def get_latest_claim_for_patient_key(db: Session, patient_key: str) -> IpdInsuranceClaim:
    """patient_key = patient_uid (P-1027) or numeric patient id."""
    key = str(patient_key).strip()
    patient: Optional[Patient] = None
    if key.isdigit():
        patient = db.query(Patient).filter(Patient.id == int(key)).first()
    if not patient:
        patient = (
            db.query(Patient)
            .filter(Patient.patient_uid.ilike(key))
            .first()
        )
    if not patient:
        raise HTTPException(status_code=404, detail="Insurance patient not found")

    claim = (
        _claim_query(db)
        .filter(IpdInsuranceClaim.patient_id == patient.id)
        .join(IpdAdmission, IpdAdmission.id == IpdInsuranceClaim.admission_id)
        .order_by(IpdAdmission.admitted_at.desc(), IpdInsuranceClaim.id.desc())
        .first()
    )
    if not claim:
        raise HTTPException(
            status_code=404,
            detail="No insurance claim found for this patient",
        )
    return claim


def list_insurance_patients(
    db: Session,
    *,
    search: Optional[str] = None,
    claim_type: Optional[str] = None,
    status: Optional[str] = None,
    ward: Optional[str] = None,
    page: int = 1,
    limit: int = 20,
) -> dict:
    page = max(page, 1)
    limit = min(max(limit, 1), 100)

    query = (
        db.query(IpdInsuranceClaim)
        .join(IpdAdmission, IpdAdmission.id == IpdInsuranceClaim.admission_id)
        .join(Patient, Patient.id == IpdInsuranceClaim.patient_id)
        .options(
            joinedload(IpdInsuranceClaim.admission).joinedload(IpdAdmission.bills),
        )
    )

    # Default list = cashless for insurance patients table
    if claim_type:
        ct = claim_type.strip().lower()
        if ct in {"cashless", "insurance_cashless"}:
            query = query.filter(IpdInsuranceClaim.claim_type == "cashless")
        elif ct in {"pay_and_claim", "copay", "insurance_copay"}:
            query = query.filter(IpdInsuranceClaim.claim_type == "pay_and_claim")
    else:
        query = query.filter(IpdInsuranceClaim.claim_type == "cashless")

    if status:
        query = query.filter(IpdAdmission.status == status)
    if ward:
        query = query.filter(IpdAdmission.ward_name.ilike(ward.strip()))
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Patient.first_name.ilike(term),
                Patient.last_name.ilike(term),
                Patient.patient_uid.ilike(term),
                Patient.phone.ilike(term),
                IpdInsuranceClaim.policy_no.ilike(term),
                IpdInsuranceClaim.insurer.ilike(term),
                IpdAdmission.admission_no.ilike(term),
            )
        )

    total = query.count()
    rows = (
        query.order_by(IpdAdmission.admitted_at.desc(), IpdInsuranceClaim.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    items = []
    for claim in rows:
        bundle = serialize_patient_bundle(db, claim)
        patient = bundle["patient"]
        items.append(
            {
                **patient,
                "id": patient["id"],
                "admissionId": patient["admissionId"],
                "claimId": patient["claimId"],
                "patientName": patient["patientName"],
                "uhid": patient["uhid"],
                "ageGender": patient["ageGender"],
                "coverage": patient["coverage"],
                "insurer": patient["insurer"],
                "policyNo": patient["policyNo"],
                "availableSi": patient["availableSi"],
                "policyStatus": patient["policyStatus"],
            }
        )

    return {"items": items, "total": total, "page": page, "limit": limit}


def list_insurance_bills(
    db: Session,
    *,
    search: Optional[str] = None,
    page: int = 1,
    limit: int = 20,
) -> dict:
    page = max(page, 1)
    limit = min(max(limit, 1), 100)
    query = (
        db.query(IpdInsuranceClaim)
        .join(IpdAdmission, IpdAdmission.id == IpdInsuranceClaim.admission_id)
        .join(Patient, Patient.id == IpdInsuranceClaim.patient_id)
        .options(
            joinedload(IpdInsuranceClaim.admission).joinedload(IpdAdmission.bills),
        )
        .filter(
            IpdInsuranceClaim.claim_type == "cashless",
            IpdAdmission.status == "admitted",
        )
    )
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Patient.first_name.ilike(term),
                Patient.last_name.ilike(term),
                Patient.patient_uid.ilike(term),
                IpdAdmission.admission_no.ilike(term),
            )
        )
    total = query.count()
    rows = (
        query.order_by(IpdAdmission.admitted_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    items = []
    for claim in rows:
        c = serialize_claim(db, claim)
        items.append(
            {
                "id": c["id"],
                "patient_id": c.get("uhid") or c["patient_id"],
                "patientId": c.get("uhid") or c["patient_id"],
                "ipd_id": c.get("ipd_id"),
                "ipdId": c.get("ipd_id"),
                "patient_name": c.get("patient_name"),
                "patientName": c.get("patient_name"),
                "uhid": c.get("uhid"),
                "age_gender": c.get("age_gender"),
                "ageGender": c.get("age_gender"),
                "admitted": c.get("admission_date"),
                "doctor": c.get("doctor"),
                "ward_room": c.get("ward_room"),
                "wardRoom": c.get("ward_room"),
                "coverage": c.get("coverage"),
                "net_bill": c.get("net_bill"),
                "netBill": c.get("net_bill"),
                "claimed": c.get("claimed"),
                "claimed_amount": c.get("claimed_amount"),
                "claimedAmount": c.get("claimedAmount"),
                "estimate_amount": c.get("estimate_amount"),
                "estimateAmount": c.get("estimateAmount"),
                "approved": c.get("approved"),
                "patient_paid": c.get("patient_paid"),
                "patientPaid": c.get("patient_paid"),
                "claim_label": c.get("claim_label"),
                "claimLabel": c.get("claim_label"),
                "coverage_source": c.get("coverage_source"),
                "coverageSource": c.get("coverage_source"),
                "insurance_share": c.get("insurance_share"),
                "insuranceShare": c.get("insurance_share"),
                "patient_share": c.get("patient_share"),
                "patientShare": c.get("patient_share"),
                "patient_paid_total": c.get("patient_paid_total"),
                "patientPaidTotal": c.get("patient_paid_total"),
                "patient_balance": c.get("patient_balance"),
                "patientBalance": c.get("patient_balance"),
            }
        )
    return {"items": items, "total": total, "page": page, "limit": limit}


_RETIRED_CLAIM_STATUSES = {
    "under_review",
    "partially_approved",
    "settled",
    "submitted",
    "closed",
}


def resolve_claim_status_update(
    *,
    current_status: str,
    approved_amount: float,
    insurance_received: float,
    reopen: bool = False,
    reject: bool = False,
    rejection_reason: Optional[str] = None,
    approved_amount_sent: bool = False,
) -> dict:
    """Server-side claim status. The client does not choose approved vs pending."""
    current = (current_status or "pending").strip().lower()
    if current == "under_review":
        current = "pending"
    approved = round(float(approved_amount or 0), 2)
    if current in {"partially_approved", "settled"} and approved > 0:
        current = "approved"
    received = round(float(insurance_received or 0), 2)
    reason = (rejection_reason or "").strip()

    if reopen and reject:
        raise HTTPException(
            status_code=400,
            detail="Choose either reopen or reject, not both.",
        )
    if reopen:
        if current != "rejected":
            raise HTTPException(
                status_code=400,
                detail="Only a rejected claim can be reopened.",
            )
        current = "pending"
    if reject:
        if current == "approved":
            raise HTTPException(
                status_code=400,
                detail="An approved claim cannot be rejected directly.",
            )
        if current not in {"pending", "rejected"}:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot reject a claim from status {current}.",
            )
        if not reason:
            raise HTTPException(
                status_code=400,
                detail="A rejection reason is required.",
            )
        return {
            "claim_status": "rejected",
            "approved_amount": 0.0,
            "rejection_reason": reason,
        }
    if approved + 0.009 < received:
        raise HTTPException(
            status_code=400,
            detail=(
                "Approved amount cannot be reduced below insurance already received "
                f"({received:.2f}). Record an adjustment instead of deleting payments."
            ),
        )
    if current == "rejected":
        if approved_amount_sent and approved > 0:
            raise HTTPException(
                status_code=400,
                detail="Reopen the rejected claim before entering an approved amount.",
            )
        return {
            "claim_status": "rejected",
            "approved_amount": 0.0,
            "rejection_reason": reason or None,
        }
    if approved > 0 and current in {"pending", "approved"}:
        return {
            "claim_status": "approved",
            "approved_amount": approved,
            "rejection_reason": None,
        }
    if approved <= 0 and current == "approved" and received <= 0.009:
        return {
            "claim_status": "pending",
            "approved_amount": 0.0,
            "rejection_reason": None,
        }
    return {
        "claim_status": current if current in {"pending", "approved", "rejected"} else "pending",
        "approved_amount": approved,
        "rejection_reason": None,
    }


def update_claim(
    db: Session,
    claim: IpdInsuranceClaim,
    payload: IpdInsuranceClaimUpdate,
) -> IpdInsuranceClaim:
    claim = (
        db.query(IpdInsuranceClaim)
        .filter(IpdInsuranceClaim.id == claim.id)
        .with_for_update()
        .one()
    )
    admission = claim.admission or h.get_admission(db, claim.admission_id)
    if (admission.status or "") != "admitted":
        raise HTTPException(
            status_code=400,
            detail="Cannot edit billing for a closed admission",
        )
    data = payload.model_dump(exclude_unset=True, by_alias=False)
    requested_status = str(data.pop("claim_status", "") or "").strip().lower()
    reopen = bool(data.pop("reopen_claim", False))
    rejection_reason = data.pop("rejection_reason", None)
    if requested_status in _RETIRED_CLAIM_STATUSES:
        requested_status = ""
    elif requested_status and requested_status not in {"pending", "approved", "rejected"}:
        raise HTTPException(
            status_code=400,
            detail="Claim status must be pending, approved, or rejected.",
        )
    reject = requested_status == "rejected"
    if "claimed" in data and "claimed_amount" not in data:
        data["claimed_amount"] = data.pop("claimed")
    else:
        data.pop("claimed", None)

    field_map = {
        "insurer": "insurer",
        "policy_no": "policy_no",
        "policy_holder": "policy_holder",
        "relationship": "relationship",
        "member_id": "member_id",
        "claimed_amount": "claimed_amount",
        "estimate_amount": "estimate_amount",
        "policy_status": "policy_status",
        "approved_amount": "approved_amount",
        "available_si": "available_si",
    }
    for src, dest in field_map.items():
        if src in data and data[src] is not None:
            value = data[src]
            if isinstance(value, str):
                value = value.strip()
            setattr(claim, dest, value)

    received = round(
        sum(
            float(p.get("amount") or 0)
            for p in (claim.insurance_payments or [])
            if isinstance(p, dict)
        ),
        2,
    )
    approved_now = round(float(claim.approved_amount or 0), 2)
    policy_cap = claim.claimed_amount
    if policy_cap is not None and float(policy_cap) > 0 and approved_now > float(policy_cap) + 0.009:
        raise HTTPException(
            status_code=400,
            detail="Approved amount cannot exceed the policy coverage amount.",
        )
    if claim.available_si is not None and approved_now > float(claim.available_si) + 0.009:
        raise HTTPException(
            status_code=400,
            detail="Approved amount cannot exceed the available sum insured.",
        )
    if received > approved_now + 0.009 and not reject:
        raise HTTPException(
            status_code=400,
            detail=(
                "Approved amount cannot be reduced below insurance already received "
                f"({received:.2f}). Record an adjustment instead of deleting payments."
            ),
        )

    resolved = resolve_claim_status_update(
        current_status=claim.claim_status,
        approved_amount=0.0 if reject else approved_now,
        insurance_received=received,
        reopen=reopen,
        reject=reject,
        rejection_reason=rejection_reason,
        approved_amount_sent="approved_amount" in data or reject,
    )
    claim.claim_status = resolved["claim_status"]
    claim.approved_amount = resolved["approved_amount"]
    if resolved["claim_status"] == "rejected":
        claim.rejection_reason = resolved["rejection_reason"]
    elif reopen:
        claim.rejection_reason = (
            f"Reopened. Previous reason: {claim.rejection_reason}"
            if claim.rejection_reason
            else claim.rejection_reason
        )

    claim.updated_at = _now()

    if claim.policy_no:
        patient = db.query(Patient).filter(Patient.id == claim.patient_id).first()
        if patient:
            patient.insurance_policy_no = claim.policy_no

    db.commit()
    db.refresh(claim)
    return claim


def update_patient_insurance(
    db: Session,
    patient_key: str,
    payload: IpdInsuranceClaimUpdate,
) -> dict:
    claim = get_latest_claim_for_patient_key(db, patient_key)
    update_claim(db, claim, payload)
    claim = get_claim_by_id(db, claim.id)
    return serialize_patient_bundle(db, claim)


def get_admission_insurance(db: Session, admission_id: int) -> dict:
    claim = (
        _claim_query(db)
        .filter(IpdInsuranceClaim.admission_id == admission_id)
        .first()
    )
    if not claim:
        raise HTTPException(status_code=404, detail="Admission has no insurance profile")
    return serialize_claim(db, claim)


def update_admission_insurance(
    db: Session,
    admission_id: int,
    payload: IpdInsuranceClaimUpdate,
) -> dict:
    claim = (
        _claim_query(db)
        .filter(IpdInsuranceClaim.admission_id == admission_id)
        .first()
    )
    if not claim:
        raise HTTPException(status_code=404, detail="Admission has no insurance profile")
    update_claim(db, claim, payload)
    claim = get_claim_by_id(db, claim.id)
    return serialize_claim(db, claim)


def add_payment(
    db: Session,
    claim: IpdInsuranceClaim,
    payload: IpdInsurancePaymentIn,
    *,
    kind: str,
    recorded_by: Optional[int] = None,
) -> dict:
    if kind not in {"insurance", "patient"}:
        raise HTTPException(status_code=400, detail="Unknown payment kind")
    amount = round(float(payload.amount), 2)
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Enter a payment amount greater than zero")
    if kind == "patient" and (payload.mode or "").strip():
        opd_settings_service.validate_payment_mode(db, payment_mode=payload.mode)

    locked = (
        db.query(IpdInsuranceClaim)
        .filter(IpdInsuranceClaim.id == claim.id)
        .with_for_update()
        .one()
    )
    paid_at = payload.paid_at or _iso(_now())
    entry = {
        "id": f"{kind}-{int(_now().timestamp() * 1000)}",
        "amount": amount,
        "paid_at": paid_at,
        "reference": payload.reference,
        "notes": payload.notes,
        "mode": payload.mode,
        "idempotency_key": (payload.idempotency_key or "").strip() or None,
        "recorded_by": recorded_by,
    }
    if kind == "insurance":
        if (locked.claim_status or "").strip().lower() != "approved":
            raise HTTPException(
                status_code=400,
                detail="Insurance payments require an approved claim",
            )
        from Services.ipd_service import refresh_cashless_bill_balances

        net_bill = _live_charge_subtotal(db, locked.admission_id)
        received = sum(
            float(p.get("amount") or 0)
            for p in (locked.insurance_payments or [])
            if isinstance(p, dict)
        )
        split = insurance_split(
            net_bill,
            approved=locked.approved_amount,
            claim_status=locked.claim_status,
            insurance_received=received,
        )
        if split["insurance_share"] <= 0.009:
            raise HTTPException(
                status_code=400,
                detail="There is no approved insurance amount to collect against",
            )
        remaining = split["insurance_outstanding"]
        if amount > remaining + 0.009:
            raise HTTPException(
                status_code=400,
                detail=f"Payment exceeds the remaining approved balance of {remaining:.2f}",
            )
        payments = list(locked.insurance_payments or [])
        if duplicate_insurance_payment(payments, entry):
            raise HTTPException(status_code=409, detail="This insurance payment was already recorded")
        payments.append(entry)
        locked.insurance_payments = payments
        flag_modified(locked, "insurance_payments")
        refresh_cashless_bill_balances(db, locked.admission_id)
    else:
        payments = list(locked.patient_payments or [])
        if duplicate_insurance_payment(payments, entry):
            raise HTTPException(status_code=409, detail="This patient payment was already recorded")
        payments.append(entry)
        locked.patient_payments = payments
        flag_modified(locked, "patient_payments")
    locked.updated_at = _now()
    db.commit()
    db.refresh(locked)
    return serialize_claim(db, get_claim_by_id(db, locked.id))
