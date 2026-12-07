"""Shared OPD helpers used across opd services."""
from datetime import datetime
from typing import List, Optional, Tuple

from fastapi import HTTPException
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from Models.department import Department
from Models.opd_billing import BillItem, PaymentTransaction
from Models.patient import OpdVisit, Patient
from Models.role import Role
from Models.user import User
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
DOCTOR_ROLE = "doctor"
VALID_PAYMENT_MODES = frozenset({"cash", "card", "upi", "insurance"})


def now_ist() -> datetime:
    return datetime.now(IST)


def today_start_ist() -> datetime:
    return now_ist().replace(hour=0, minute=0, second=0, microsecond=0)


def today_ist_date():
    """Calendar date in Asia/Kolkata (use for queue_date and daily filters)."""
    return now_ist().date()


def display_name(first: str, last: Optional[str] = None, prefix: str = "") -> str:
    return f"{prefix}{first} {last or ''}".strip()


def validate_payment_mode(payment_mode: str) -> None:
    if payment_mode not in VALID_PAYMENT_MODES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid payment_mode. Use: {', '.join(sorted(VALID_PAYMENT_MODES))}",
        )


def ensure_immediate_payment_valid(
    payment_mode: str,
    pay_later: bool,
    paid: float,
    transaction_reference: Optional[str] = None,
    db: Optional[Session] = None,
) -> None:
    """Validate payment mode and card/upi reference when recording payment now."""
    if pay_later or paid <= 0:
        return
    validate_payment_mode(payment_mode)
    if db is not None:
        from Services.opd_settings_service import validate_payment_mode as validate_enabled_mode

        validate_enabled_mode(db, payment_mode=payment_mode)
    ref = (transaction_reference or "").strip()
    if payment_mode in ("card", "upi") and not ref:
        raise HTTPException(
            status_code=400,
            detail=(
                "transaction_reference is required when payment_mode is 'card' or 'upi'. "
                "Send the UPI UTR / Card RRN or approval code from the payment receipt."
            ),
        )


def bill_totals_from_subtotal(subtotal: float, gst_percent: float) -> Tuple[float, float, float]:
    gst_amount = round(subtotal * gst_percent / 100, 2)
    return subtotal, gst_amount, round(subtotal + gst_amount, 2)


def bill_totals(registration_fee: float, consultation_fee: float, gst_percent: float) -> Tuple[float, float, float]:
    return bill_totals_from_subtotal(registration_fee + consultation_fee, gst_percent)


def get_department(db: Session, department_id: int) -> Department:
    dept = db.query(Department).filter(Department.id == department_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")
    return dept


def get_doctor_in_department(db: Session, doctor_id: int, department_id: int) -> User:
    from Services.module_access_service import user_ids_assigned_to_department

    doctor = (
        db.query(User)
        .join(Role, User.role_id == Role.id)
        .filter(
            User.id == doctor_id,
            User.department_id == department_id,
            User.is_active.is_(True),
            Role.name == DOCTOR_ROLE,
        )
        .first()
    )
    if doctor is None and doctor_id in user_ids_assigned_to_department(db, "doctor", department_id):
        doctor = (
            db.query(User)
            .filter(User.id == doctor_id, User.is_active.is_(True), User.deleted_at.is_(None))
            .first()
        )
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found in the selected department")
    return doctor


def list_doctors_in_department(db: Session, department_id: int) -> Tuple[Department, list[User]]:
    dept = get_department(db, department_id)
    from Services.module_access_service import user_ids_assigned_to_department

    doctors = (
        db.query(User)
        .join(Role, User.role_id == Role.id)
        .filter(
            User.department_id == department_id,
            User.is_active.is_(True),
            Role.name == DOCTOR_ROLE,
        )
        .all()
    )
    extra_ids = [
        user_id
        for user_id in user_ids_assigned_to_department(db, "doctor", department_id)
        if user_id not in {doctor.id for doctor in doctors}
    ]
    if extra_ids:
        doctors.extend(
            db.query(User)
            .filter(User.id.in_(extra_ids), User.is_active.is_(True), User.deleted_at.is_(None))
            .all()
        )
    return dept, doctors


def next_patient_uid(db: Session) -> str:
    last = db.query(func.max(Patient.id)).scalar()
    return f"P-{1000 + (last or 0) + 1}"


def next_visit_numbers(db: Session) -> Tuple[str, str]:
    last = db.query(func.max(OpdVisit.id)).scalar() or 0
    seq = last + 1
    today = now_ist().strftime("%Y%m%d")
    return f"BILL-{seq:03d}", f"OPD-{today}-{seq:03d}"


def next_appointment_uid(db: Session) -> str:
    from Models.opd_billing import Appointment

    last = db.query(func.max(Appointment.id)).scalar() or 0
    return f"APT-{last + 1:04d}"


def get_patient(db: Session, patient_id: int) -> Patient:
    patient = db.query(Patient).filter(Patient.id == patient_id, Patient.is_active.is_(True)).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    return patient


def get_patient_record(db: Session, patient_id: int) -> Patient:
    """Patient row for bills and payment history, including a deactivated profile."""
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    return patient


def get_visit_with_relations(db: Session, visit_id: int):
    row = (
        db.query(OpdVisit, Patient, User, Department)
        .join(Patient, OpdVisit.patient_id == Patient.id)
        .outerjoin(User, OpdVisit.doctor_id == User.id)
        .outerjoin(Department, OpdVisit.department_id == Department.id)
        .filter(OpdVisit.id == visit_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Visit not found")
    return row


def save_default_bill_items(db: Session, visit: OpdVisit, doctor: Optional[User]) -> None:
    """Store registration and consultation only when those fees were actually charged."""
    rows = []
    if float(visit.registration_fee or 0) > 0:
        rows.append(
            BillItem(
                visit_id=visit.id,
                description="Registration Fee",
                qty=1,
                unit_price=visit.registration_fee,
                amount=visit.registration_fee,
            )
        )
    if float(visit.consultation_fee or 0) > 0:
        consultation_label = (
            f"Dr. {doctor.first_name} Consultation" if doctor else "Doctor Consultation"
        )
        rows.append(
            BillItem(
                visit_id=visit.id,
                description=consultation_label,
                qty=1,
                unit_price=visit.consultation_fee,
                amount=visit.consultation_fee,
            )
        )
    if rows:
        db.add_all(rows)


def save_extra_bill_items(db: Session, visit_id: int, items: List[dict]) -> float:
    total = 0.0
    for item in items:
        amount = round(item["qty"] * item["unit_price"], 2)
        db.add(
            BillItem(
                visit_id=visit_id,
                description=item["description"],
                qty=item["qty"],
                unit_price=item["unit_price"],
                amount=amount,
            )
        )
        total += amount
    return total


def list_bill_items(db: Session, visit_id: int) -> List[BillItem]:
    return db.query(BillItem).filter(BillItem.visit_id == visit_id).all()


def record_payment(
    db: Session,
    visit: OpdVisit,
    amount: float,
    payment_mode: str,
    recorded_by: int,
    transaction_reference: Optional[str] = None,
) -> PaymentTransaction:
    mode = (payment_mode or "cash").strip().lower()
    if mode == "online":
        mode = "insurance"
    ensure_immediate_payment_valid(
        mode,
        pay_later=False,
        paid=amount,
        transaction_reference=transaction_reference,
        db=db,
    )
    txn = PaymentTransaction(
        visit_id=visit.id,
        amount=amount,
        payment_mode=mode,
        transaction_reference=transaction_reference,
        paid_at=now_ist(),
        recorded_by=recorded_by,
    )
    db.add(txn)
    db.flush()
    if amount and amount > 0:
        from Services.hospital_admin_email_service import queue_patient_event

        queue_patient_event(
            db,
            patient_id=visit.patient_id,
            job_type="opd_payment_receipt",
            template_name="billing/opd_payment_receipt.html",
            subject="SaffoCare OPD payment receipt",
            idempotency_key=f"opd_receipt:{txn.id}",
            details={
                "amount": f"INR {amount:,.2f}",
                "bill_number": visit.bill_number or "",
                "paid_at": txn.paid_at.isoformat() if txn.paid_at else "",
                "payment_mode": mode,
            },
        )
    new_paid = round((visit.paid_amount or 0) + amount, 2)
    visit.paid_amount = new_paid
    visit.payment_mode = mode
    visit.paid_at = now_ist()
    visit.balance_due = round(max(visit.grand_total - new_paid, 0), 2)
    visit.payment_status = "paid" if visit.balance_due <= 0 else "partial"
    return txn


def _payment_status_for_amounts(grand_total: float, paid_amount: float) -> tuple[float, float, str]:
    grand = round(float(grand_total or 0), 2)
    paid = round(min(max(float(paid_amount or 0), 0.0), grand), 2)
    balance = round(max(grand - paid, 0), 2)
    if balance <= 0.01:
        return paid, 0.0, "paid"
    if paid > 0.01:
        return paid, balance, "partial"
    return 0.0, grand, "pending"


def repair_visit_payment_ledger(db: Session) -> int:
    """Cap overstated payment rows and realign visit paid/balance to grand_total.

    Uses Core SQL so it can run from scripts/alembic without loading User mappers.
    Returns the number of visits that were changed.
    """
    visits = db.execute(
        text(
            """
            SELECT id, grand_total, paid_amount, balance_due, payment_status
            FROM opd_visits
            WHERE status IS DISTINCT FROM 'cancelled'
            """
        )
    ).mappings().all()
    updated = 0
    for visit in visits:
        visit_id = visit["id"]
        txns = db.execute(
            text(
                """
                SELECT id, amount
                FROM payment_transactions
                WHERE visit_id = :visit_id
                ORDER BY paid_at DESC, id DESC
                """
            ),
            {"visit_id": visit_id},
        ).mappings().all()
        grand = round(float(visit["grand_total"] or 0), 2)
        txn_sum = round(sum(float(t["amount"] or 0) for t in txns), 2)
        changed = False
        if txn_sum > grand + 0.01:
            excess = round(txn_sum - grand, 2)
            for txn in txns:
                if excess <= 0.01:
                    break
                amount = round(float(txn["amount"] or 0), 2)
                if amount <= excess + 0.01:
                    db.execute(
                        text("DELETE FROM payment_transactions WHERE id = :id"),
                        {"id": txn["id"]},
                    )
                    excess = round(excess - amount, 2)
                else:
                    db.execute(
                        text("UPDATE payment_transactions SET amount = :amount WHERE id = :id"),
                        {"amount": round(amount - excess, 2), "id": txn["id"]},
                    )
                    excess = 0.0
                changed = True
            txn_sum = round(
                float(
                    db.execute(
                        text(
                            """
                            SELECT COALESCE(SUM(amount), 0)
                            FROM payment_transactions
                            WHERE visit_id = :visit_id
                            """
                        ),
                        {"visit_id": visit_id},
                    ).scalar()
                    or 0
                ),
                2,
            )

        paid, balance, status = _payment_status_for_amounts(grand, txn_sum)
        stored_paid = round(float(visit["paid_amount"] or 0), 2)
        stored_balance = round(float(visit["balance_due"] or 0), 2)
        if stored_paid != paid or stored_balance != balance or (visit["payment_status"] or "") != status:
            db.execute(
                text(
                    """
                    UPDATE opd_visits
                    SET paid_amount = :paid,
                        balance_due = :balance,
                        payment_status = :status
                    WHERE id = :id
                    """
                ),
                {
                    "paid": paid if paid > 0.01 else None,
                    "balance": balance,
                    "status": status,
                    "id": visit_id,
                },
            )
            changed = True
        if changed:
            updated += 1
    return updated


def payment_history_rows(db: Session, visit_id: int) -> list[dict]:
    rows = (
        db.query(PaymentTransaction)
        .filter(PaymentTransaction.visit_id == visit_id)
        .order_by(PaymentTransaction.paid_at.asc())
        .all()
    )
    return [
        {
            "date": r.paid_at.strftime("%d %b %Y") if r.paid_at else "",
            "mode": r.payment_mode,
            "ref": r.transaction_reference or "—",
            "amount": r.amount,
        }
        for r in rows
    ]


def normalize_aadhaar(value: str) -> str:
    return value.replace(" ", "").replace("-", "").strip()