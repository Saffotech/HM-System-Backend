"""OPD & billing — patients, visits, bills, payments, dashboard."""
import re
from datetime import timedelta
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy import String, case, cast, func
from sqlalchemy.orm import Session
from Models.ipd import IpdAdmission
from Models.department import Department
from Models.opd_billing import Appointment, AppointmentStatus, BillItem, PaymentTransaction
from Models.patient import OpdVisit, Patient, RegistrationSource
from Models.user import User
from Schemas.opd_schema import (
    BillLineItem,
    BillListItem,
    BillPreviewRequest,
    BillPreviewResponse,
    BillSummary,
    BillUpdateRequest,
    CollectPayment,
    GenerateBillRequest,
    OpdVisitCreate,
    PatientRegisterRequest,
    QueueResponse,
    QueueVisitItem,
    BillingVisitsTodayResponse,
    DashboardRecentPatient,
    OpdDashboardResponse,
    RegisterSuccessResponse,
    VisitBillingFields,
    VisitSuccessResponse,
)
from Schemas.patient_schema import PatientOut, PatientUpdate, gender_code_to_label
from Services import hospital_settings_service
from Services import opd_helpers as h
from Services import appointment_service
from Services import opd_settings_service
from Services import patient_service
from Services.queue_enqueue_service import enqueue_after_payment_with_notifications
from Services.opd_notification_helpers import notify_opd_payment_pending

# Re-export helpers used by router
get_patient = h.get_patient
get_patient_record = h.get_patient_record
list_doctors_in_department = h.list_doctors_in_department
display_name = h.display_name


def _finalize_visit_appointment_and_queue(
    db: Session,
    visit: OpdVisit,
    apt: Optional[Appointment],
    *,
    handled_by: int,
) -> None:
    if apt is not None:
        visit.appointment_id = apt.id
        db.flush()
    enqueue_after_payment_with_notifications(db, visit, handled_by=handled_by)
    if visit.payment_status in ("pending", "partial"):
        notify_opd_payment_pending(db, visit, created_by=handled_by)

def _ensure_patient_not_active_in_ipd(
    db: Session,
    patient_id: int,
) -> None:
    active_admission = (
        db.query(IpdAdmission.id)
        .filter(
            IpdAdmission.patient_id == patient_id,
            IpdAdmission.status == "admitted",
        )
        .first()
    )

    if active_admission:
        raise HTTPException(
            status_code=409,
            detail=(
                "This patient currently has an active IPD admission. "
                "A new OPD visit cannot be booked through normal OPD billing."
            ),
        )

def _preview_consultation_fee(pricing, data: BillPreviewRequest) -> float:
    """Doctor fee for a bill preview.

    A selected doctor is resolved the same way as a saved visit: that doctor's
    fee, then the department fee, then the hospital default. Register New
    Patient still posts only the fee it calculated and omits the doctor id.
    That sent amount is the consultation line. It must not be replaced by the
    hospital default (₹500), which dropped a ₹700 doctor fee from the bill.
    """
    if not pricing.consultation_enabled:
        return 0.0
    if data.doctor_id is not None:
        return opd_settings_service.resolve_consultation_fee(
            pricing,
            doctor_id=data.doctor_id,
            department_id=data.department_id,
        )
    if "consultation_fee" in data.model_fields_set:
        return float(data.consultation_fee)
    return float(pricing.consultation_fee)


def build_bill_preview(db: Session, data: BillPreviewRequest) -> BillPreviewResponse:
    """Preview using Admin OPD pricing (same resolver as create_visit)."""
    pricing = opd_settings_service.get_pricing(db)
    registration_fee = (
        0.0
        if float(data.registration_fee or 0) == 0
        else float(pricing.registration_fee)
    )
    gst_percent = float(pricing.gst_percent)
    consultation_fee = _preview_consultation_fee(pricing, data)

    subtotal, gst_amount, grand_total = h.bill_totals(
        registration_fee, consultation_fee, gst_percent
    )
    return BillPreviewResponse(
        bill_items=[
            BillLineItem(
                description="Registration Fee",
                qty=1,
                unit_price=registration_fee,
                amount=registration_fee,
            ),
            BillLineItem(
                description="Doctor Consultation",
                qty=1,
                unit_price=consultation_fee,
                amount=consultation_fee,
            ),
        ],
        summary=BillSummary(
            subtotal=subtotal,
            gst_percent=gst_percent,
            gst_amount=gst_amount,
            grand_total=grand_total,
        ),
    )


def list_department_doctors_with_fees(db: Session, department_id: int) -> dict:
    """Doctors in a department with consultation_fee from Admin OPD pricing."""
    dept, doctors = h.list_doctors_in_department(db, department_id)
    pricing = opd_settings_service.get_pricing(db)
    return {
        "department": dept.name,
        "doctors": [
            {
                "id": d.id,
                "name": h.display_name(d.first_name, d.last_name, prefix="Dr. "),
                "department_id": department_id,
                "department_name": dept.name,
                "consultation_fee": opd_settings_service.resolve_consultation_fee(
                    pricing,
                    doctor_id=d.id,
                    department_id=department_id,
                ),
            }
            for d in doctors
        ],
    }


def patient_to_model(data: PatientRegisterRequest, patient_uid: str, registered_by: int) -> Patient:
    """Back-compat wrapper — shared Patient Master builder lives in patient_service."""
    return patient_service.patient_to_model(
        data,
        patient_uid,
        registered_by,
        registration_source=RegistrationSource.OPD,
    )


def _money_close(left: float, right: float) -> bool:
    return abs(round(float(left), 2) - round(float(right), 2)) <= 0.01


def _extra_items_subtotal(extra_items: Optional[List[dict]]) -> float:
    total = 0.0
    for item in extra_items or []:
        total += round(float(item["qty"]) * float(item["unit_price"]), 2)
    return round(total, 2)


def _consultation_fee_for_generated_bill(
    pricing,
    *,
    requested: float,
    resolved: float,
    include_consultation: Optional[bool],
    allow_exclude: bool,
    allow_manual_price: bool,
) -> float:
    """Consultation is a billed service. Payment amount does not remove it.

    include_consultation false is an explicit waiver and needs an administrator.
    A requested fee is used only when manual prices are allowed and the user
    may override. Otherwise the configured doctor fee is billed.
    """
    if not pricing.consultation_enabled:
        return 0.0
    if include_consultation is False:
        if not allow_exclude:
            raise HTTPException(
                status_code=403,
                detail="Removing the consultation charge requires an administrator.",
            )
        return 0.0
    if allow_manual_price and requested > 0:
        return float(requested)
    return float(resolved)


def create_visit(
    db: Session,
    patient: Patient,
    billing: VisitBillingFields,
    registered_by: int,
    *,
    pay_later: bool = False,
    payment_mode: str = "cash",
    amount_received: Optional[float] = None,
    extra_items: Optional[List[dict]] = None,
    transaction_reference: Optional[str] = None,
    bill_from_selection: bool = False,
    include_consultation: Optional[bool] = None,
    allow_exclude_consultation: bool = False,
    allow_manual_price: bool = False,
    discount_percent: float = 0.0,
    allow_registration_waiver: bool = False,
) -> OpdVisit:
    # Prevent normal OPD visits for currently admitted IPD patients.
    _ensure_patient_not_active_in_ipd(db, patient.id)
    h.get_department(db, billing.department_id)
    doctor = h.get_doctor_in_department(db, billing.doctor_id, billing.department_id)

    # Admin Pricing & tax (opd_settings.extra.pricing) is the source of truth.
    pricing = opd_settings_service.get_pricing(db)
    registration_fee, consultation_fee, gst_percent = opd_settings_service.resolve_visit_fees(
        pricing,
        doctor_id=billing.doctor_id,
        department_id=billing.department_id,
        registration_fee=billing.registration_fee,
        allow_registration_waiver=allow_registration_waiver,
    )
    extra_items = opd_settings_service.validate_extra_bill_items(
        pricing, extra_items, allow_custom_price=allow_manual_price
    )

    if bill_from_selection:
        consultation_fee = _consultation_fee_for_generated_bill(
            pricing,
            requested=float(billing.consultation_fee or 0),
            resolved=consultation_fee,
            include_consultation=include_consultation,
            allow_exclude=allow_exclude_consultation,
            allow_manual_price=allow_manual_price and bool(pricing.allow_manual_price_entry),
        )

    subtotal = registration_fee + consultation_fee
    if extra_items:
        for item in extra_items:
            subtotal += round(item["qty"] * item["unit_price"], 2)

    gross_subtotal = round(subtotal, 2)
    discount_amount = 0.0
    if discount_percent and discount_percent > 0 and gross_subtotal > 0:
        discount_amount = round(gross_subtotal * float(discount_percent) / 100.0, 2)
        subtotal = round(gross_subtotal - discount_amount, 2)
    subtotal, gst_amount, grand_total = h.bill_totals_from_subtotal(subtotal, gst_percent)
    bill_number, token_number = h.next_visit_numbers(db)

    if pay_later:
        paid = 0.0
    elif amount_received is not None:
        paid = round(min(max(float(amount_received), 0.0), grand_total), 2)
    else:
        paid = grand_total

    h.ensure_immediate_payment_valid(
        payment_mode, pay_later, paid, transaction_reference, db=db
    )

    # Ledger starts unpaid. record_payment is the only writer of paid_amount.
    visit = OpdVisit(
        bill_number=bill_number,
        token_number=token_number,
        patient_id=patient.id,
        department_id=billing.department_id,
        doctor_id=billing.doctor_id,
        registration_fee=registration_fee,
        consultation_fee=consultation_fee,
        subtotal=subtotal,
        gst_percent=gst_percent,
        gst_amount=gst_amount,
        grand_total=grand_total,
        payment_status="pending",
        payment_mode=None,
        paid_amount=None,
        balance_due=grand_total,
        paid_at=None,
        status="doctor_assigned",
        registered_by=registered_by,
    )
    db.add(visit)
    db.flush()

    h.save_default_bill_items(db, visit, doctor)
    if extra_items:
        h.save_extra_bill_items(db, visit.id, extra_items)
    if discount_amount > 0:
        db.add(
            BillItem(
                visit_id=visit.id,
                description="Discount",
                qty=1,
                unit_price=-discount_amount,
                amount=-discount_amount,
            )
        )

    if paid > 0:
        h.record_payment(db, visit, paid, payment_mode, registered_by, transaction_reference)

    return visit


def register_new_patient(
    db: Session,
    data: PatientRegisterRequest,
    registered_by: int,
    payment_mode: str = "cash",
    pay_later: bool = False,
    amount_received: Optional[float] = None,
    transaction_reference: Optional[str] = None,
) -> RegisterSuccessResponse:
    # Shared Patient Master only — visit/appointment/bill still owned by OPD below.
    patient = patient_service.create_patient_record(
        db,
        data,
        registered_by,
        registration_source=RegistrationSource.OPD,
        require_aadhaar=True,
        commit=False,
    )
    # Keep aadhaar-normalized payload for appointment/visit fields on `data`.
    data = data.model_copy(update={"aadhaar_number": patient.aadhaar_number})

    # Resolve ONE appointment for the selected slot (reuse same patient+doctor+day).
    apt = appointment_service.resolve_appointment_for_visit(
        db,
        patient_id=patient.id,
        doctor_id=data.doctor_id,
        department_id=data.department_id,
        created_by=registered_by,
        scheduled_at=data.scheduled_at,
        appointment_id=data.appointment_id,
        reason="New patient registration",
        notes="Booked during registration",
    )

    visit = create_visit(
        db, patient, data, registered_by,
        pay_later=pay_later,
        payment_mode=payment_mode,
        amount_received=amount_received,
        transaction_reference=transaction_reference,
    )
    _finalize_visit_appointment_and_queue(db, visit, apt, handled_by=registered_by)
    login = patient_service.open_patient_login(db, patient, registered_by, require_email=True)
    if login is not None:
        from Services.hospital_admin_email_service import queue_patient_registration_email

        queue_patient_registration_email(db, patient, email=login[0], initial_password=login[1])
    db.commit()
    from Services.hospital_admin_email_service import dispatch_admin_emails

    dispatch_admin_emails(db)
    db.refresh(visit)
    db.refresh(apt)

    return RegisterSuccessResponse(
        message="Patient registered successfully",
        patient_id=patient.id,
        patient_uid=patient.patient_uid,
        bill_number=visit.bill_number,
        token_number=visit.token_number,
        visit_id=visit.id,
        appointment_id=apt.id,
        appointment_uid=apt.appointment_uid,
        scheduled_at=appointment_service.iso_scheduled_at(apt.scheduled_at),
        login_email=login[0] if login else None,
    )


def create_visit_for_existing_patient(
    db: Session,
    data: OpdVisitCreate,
    registered_by: int,
    payment_mode: str = "cash",
    pay_later: bool = False,
    amount_received: Optional[float] = None,
    transaction_reference: Optional[str] = None,
) -> VisitSuccessResponse:
    patient = h.get_patient(db, data.patient_id)
    billing = data.model_copy(update={"registration_fee": 0.0}) if data.waive_registration_fee else data

    visit = create_visit(
        db, patient, billing, registered_by,
        pay_later=pay_later,
        payment_mode=payment_mode,
        amount_received=amount_received,
        transaction_reference=transaction_reference,
        allow_registration_waiver=bool(data.waive_registration_fee),
    )

    apt: Optional[Appointment] = None
    if data.appointment_id is not None or data.scheduled_at is not None:
        apt = appointment_service.resolve_appointment_for_visit(
            db,
            patient_id=patient.id,
            doctor_id=data.doctor_id,
            department_id=data.department_id,
            created_by=registered_by,
            scheduled_at=data.scheduled_at,
            appointment_id=data.appointment_id,
            reason="OPD revisit",
            notes="Booked during registration",
        )

    _finalize_visit_appointment_and_queue(db, visit, apt, handled_by=registered_by)
    db.commit()
    from Services.hospital_admin_email_service import dispatch_admin_emails

    dispatch_admin_emails(db)
    db.refresh(visit)

    return VisitSuccessResponse(
        message="OPD visit created successfully",
        patient_id=patient.id,
        patient_uid=patient.patient_uid,
        bill_number=visit.bill_number,
        token_number=visit.token_number,
        visit_id=visit.id,
        grand_total=visit.grand_total,
        payment_status=visit.payment_status,
        appointment_id=apt.id if apt else None,
        appointment_uid=apt.appointment_uid if apt else None,
        scheduled_at=appointment_service.iso_scheduled_at(apt.scheduled_at) if apt else None,
    )

_BILLABLE_APPOINTMENT_STATUSES = frozenset({
    AppointmentStatus.scheduled.value,
    AppointmentStatus.completed.value,
})
_OPD_APPOINTMENT_TYPES = frozenset({"opd", "follow-up", "follow_up", "followup"})


def _appointment_status_value(apt: Appointment) -> str:
    return str(getattr(apt.status, "value", apt.status) or "").strip().lower()


def _appointment_type_value(apt: Appointment) -> str:
    return str(apt.appointment_type or "opd").strip().lower()


def _assert_appointment_billable(apt: Appointment) -> None:
    """Scheduled and completed OPD appointments can be billed. Cancelled and no-show cannot."""
    if _appointment_type_value(apt) not in _OPD_APPOINTMENT_TYPES:
        raise HTTPException(
            status_code=400,
            detail="OPD billing requires an OPD appointment.",
        )
    if _appointment_status_value(apt) not in _BILLABLE_APPOINTMENT_STATUSES:
        raise HTTPException(
            status_code=400,
            detail="This appointment cannot be billed.",
        )


def validate_opd_billing_eligibility(
    db: Session,
    *,
    patient: Patient,
    appointment_id: Optional[int],
) -> Appointment:
    """Gate for normal OPD bill generation.

    The patient must belong to this hospital, must not have an active IPD stay,
    and must already have an OPD appointment that is theirs and still billable.
    A new bill is blocked until the patient's outstanding OPD balances are cleared.
    Registration and revisit booking do not use this gate.
    """
    if appointment_id is None:
        raise HTTPException(
            status_code=400,
            detail="An OPD appointment or visit is required before generating an OPD bill.",
        )

    _ensure_patient_not_active_in_ipd(db, patient.id)

    apt = (
        db.query(Appointment)
        .filter(Appointment.id == appointment_id)
        .with_for_update()
        .first()
    )
    if apt is None:
        raise HTTPException(status_code=404, detail="Appointment not found")

    session_tenant = db.info.get("tenant_id")
    if (
        session_tenant is not None
        and apt.tenant_id is not None
        and int(apt.tenant_id) != int(session_tenant)
    ):
        raise HTTPException(status_code=404, detail="Appointment not found")

    if int(apt.patient_id) != int(patient.id):
        raise HTTPException(
            status_code=400,
            detail="This appointment does not belong to the selected patient.",
        )

    _assert_appointment_billable(apt)

    unpaid_bill = (
        db.query(OpdVisit.id)
        .filter(
            OpdVisit.patient_id == patient.id,
            OpdVisit.tenant_id == patient.tenant_id,
            func.lower(func.coalesce(OpdVisit.status, "")) != "cancelled",
            OpdVisit.balance_due > 0,
        )
        .first()
    )
    if unpaid_bill is not None:
        raise HTTPException(
            status_code=409,
            detail="Clear the patient's outstanding OPD balance before generating a new bill.",
        )
    return apt


def release_fresh_unbilled_appointment(db: Session, appointment_id: Optional[int]) -> None:
    """Drop a slot reserved in the same booking attempt when payment is then refused.

    Book Appointment creates the appointment before the bill request. A disabled
    payment mode must not keep that slot or hide the patient. Appointments that
    already have a bill, or that were booked earlier, are left as they are.
    """
    if not appointment_id:
        return
    apt = (
        db.query(Appointment)
        .filter(Appointment.id == appointment_id)
        .first()
    )
    if apt is None or apt.status != AppointmentStatus.scheduled:
        return
    existing = appointment_service._visit_for_appointment(db, apt)
    if existing is not None and str(existing.status or "").lower() != "cancelled":
        return
    created = apt.created_at
    if created is None:
        return
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) - created.astimezone(timezone.utc) > timedelta(minutes=3):
        return
    appointment_service.cancel_appointment(db, apt.id)


def generate_bill(
    db: Session,
    data: GenerateBillRequest,
    registered_by: int,
    *,
    allow_exclude_consultation: bool = False,
    allow_manual_price: bool = False,
    allow_registration_waiver: bool = False,
) -> VisitSuccessResponse:
    patient = h.get_patient(db, data.patient_id)
    apt = validate_opd_billing_eligibility(
        db,
        patient=patient,
        appointment_id=data.appointment_id,
    )
    extra = [
        {
            "description": i.description,
            "qty": i.qty,
            "unit_price": i.unit_price,
            "reason": i.reason,
        }
        for i in data.extra_items
    ]

    billing = VisitBillingFields(
        department_id=apt.department_id,
        doctor_id=apt.doctor_id,
        registration_fee=data.registration_fee,
        consultation_fee=data.consultation_fee,
        gst_percent=data.gst_percent,
    )
    visit = create_visit(
        db, patient, billing, registered_by,
        pay_later=data.pay_later,
        payment_mode=data.payment_mode,
        amount_received=data.amount_received,
        extra_items=extra or None,
        transaction_reference=data.transaction_reference,
        bill_from_selection=True,
        include_consultation=data.include_consultation,
        allow_exclude_consultation=allow_exclude_consultation,
        allow_manual_price=allow_manual_price,
        discount_percent=float(data.discount_percent or 0),
        allow_registration_waiver=allow_registration_waiver,
    )
    visit.appointment_id = apt.id
    db.flush()
    enqueue_after_payment_with_notifications(db, visit, handled_by=registered_by)
    if visit.payment_status in ("pending", "partial"):
        notify_opd_payment_pending(db, visit, created_by=registered_by)
    db.commit()
    db.refresh(visit)

    return VisitSuccessResponse(
        message="Bill generated successfully",
        patient_id=patient.id,
        patient_uid=patient.patient_uid,
        bill_number=visit.bill_number,
        token_number=visit.token_number,
        visit_id=visit.id,
        grand_total=visit.grand_total,
        payment_status=visit.payment_status,
        appointment_id=apt.id if apt else None,
        appointment_uid=apt.appointment_uid if apt else None,
        scheduled_at=appointment_service.iso_scheduled_at(apt.scheduled_at) if apt else None,
    )


def ensure_bill_for_appointment(
    db: Session, appointment_id: int, registered_by: int
) -> VisitSuccessResponse:
    """
    Ensure an OPD bill (visit) exists for an appointment.

    Used when Book Appointment pay-later left an appointment without a visit,
    or Collect Payment is opened for a pending/unpaid appointment with no_bill.
    """
    apt = (
        db.query(Appointment)
        .filter(Appointment.id == appointment_id)
        .with_for_update()
        .first()
    )
    if not apt:
        raise HTTPException(status_code=404, detail="Appointment not found")
    _assert_appointment_billable(apt)

    existing = appointment_service._visit_for_appointment(db, apt)
    if existing is not None:
        if existing.appointment_id != apt.id:
            existing.appointment_id = apt.id
            db.flush()
        patient = h.get_patient(db, apt.patient_id)
        db.commit()
        db.refresh(existing)
        return VisitSuccessResponse(
            message="Bill already exists for appointment",
            patient_id=patient.id,
            patient_uid=patient.patient_uid,
            bill_number=existing.bill_number,
            token_number=existing.token_number,
            visit_id=existing.id,
            grand_total=existing.grand_total,
            payment_status=existing.payment_status,
            appointment_id=apt.id,
            appointment_uid=apt.appointment_uid,
            scheduled_at=appointment_service.iso_scheduled_at(apt.scheduled_at),
        )

    patient = h.get_patient(db, apt.patient_id)
    pricing = opd_settings_service.get_pricing(db)
    consultation_fee = opd_settings_service.resolve_consultation_fee(
        pricing,
        doctor_id=apt.doctor_id,
        department_id=apt.department_id,
    )
    billing = VisitBillingFields(
        department_id=apt.department_id,
        doctor_id=apt.doctor_id,
        registration_fee=0.0,
        consultation_fee=consultation_fee,
        gst_percent=float(pricing.gst_percent),
    )
    visit = create_visit(
        db,
        patient,
        billing,
        registered_by,
        pay_later=True,
        payment_mode="cash",
        amount_received=None,
        allow_registration_waiver=True,
    )
    visit.appointment_id = apt.id
    if apt.scheduled_at is not None:
        # Align visit day with appointment day for Billing "Today" filters.
        visit.visit_date = apt.scheduled_at
    db.flush()
    notify_opd_payment_pending(db, visit, created_by=registered_by)
    db.commit()
    db.refresh(visit)

    return VisitSuccessResponse(
        message="Bill created for appointment",
        patient_id=patient.id,
        patient_uid=patient.patient_uid,
        bill_number=visit.bill_number,
        token_number=visit.token_number,
        visit_id=visit.id,
        grand_total=visit.grand_total,
        payment_status=visit.payment_status,
        appointment_id=apt.id,
        appointment_uid=apt.appointment_uid,
        scheduled_at=appointment_service.iso_scheduled_at(apt.scheduled_at),
    )


def ensure_pending_appointment_bills(db: Session, registered_by: int) -> int:
    """
    Create missing unpaid bills for today's active appointments.

    Keeps Billing "Today" / Collect Payment in sync with Appointments that were
    booked without an OpdVisit (pay-later / link race).
    """
    start = h.today_start_ist()
    end = start + timedelta(days=1)
    apts = (
        db.query(Appointment)
        .filter(
            Appointment.scheduled_at >= start,
            Appointment.scheduled_at < end,
            Appointment.status == AppointmentStatus.scheduled,
        )
        .order_by(Appointment.id.asc())
        .all()
    )
    created = 0
    for apt in apts:
        if appointment_service._visit_for_appointment(db, apt) is not None:
            continue
        ensure_bill_for_appointment(db, apt.id, registered_by)
        created += 1
    return created


def list_patients(
    db: Session,
    search: Optional[str] = None,
    page: int = 1,
    limit: int = 20,
    *,
    for_bill_search: bool = False,
    ipd_existing_patient: bool = False,
) -> dict:
    # Bill view resolves a patient by UID (P-1042). That lookup must still find a
    # deactivated profile. Name, phone, and the default list stay active-only.
    term_raw = (search or "").strip()
    include_inactive = bool(re.fullmatch(r"P-\d+", term_raw, flags=re.IGNORECASE))
    q = db.query(Patient)

    if ipd_existing_patient:
        # IPD admit search: registered patients only. Anyone already admitted
        # or discharged stays out of this list.
        stayed = (
            db.query(IpdAdmission.id)
            .filter(
                IpdAdmission.patient_id == Patient.id,
                IpdAdmission.status.in_(("admitted", "discharged")),
            )
        )
        q = q.filter(~stayed.exists())
    else:
        # OPD should display only patients registered through OPD.
        q = q.filter(Patient.registration_source == RegistrationSource.OPD)
    # Preserve existing inactive-patient handling.
    if not include_inactive:
        q = q.filter(Patient.is_active.is_(True))
    if for_bill_search:
        appointments = appointment_service.filter_appointments_for_bill_search(
            db.query(Appointment.id), db
        ).filter(
            Appointment.patient_id == Patient.id,
            Appointment.tenant_id == Patient.tenant_id,
        )
        q = q.filter(appointments.exists())
    # Match each word on its own. "Raju Khan" must hit first_name and last_name
    # on the same patient; one whole-string ilike matches neither column.
    for token in term_raw.split():
        like = f"%{token}%"
        q = q.filter(
            (Patient.first_name.ilike(like))
            | (Patient.last_name.ilike(like))
            | (Patient.phone.ilike(like))
            | (Patient.patient_uid.ilike(like))
        )
    total = q.count()
    rows = q.order_by(Patient.id.desc()).offset((page - 1) * limit).limit(limit).all()
    return {"total": total, "page": page, "limit": limit, "patients": [PatientOut.model_validate(p) for p in rows]}


def get_patient_profile(db: Session, patient_id: int) -> dict:
    patient = h.get_patient_record(db, patient_id)
    visits = (
        db.query(OpdVisit)
        .filter(OpdVisit.patient_id == patient_id)
        .order_by(OpdVisit.visit_date.desc())
        .limit(20)
        .all()
    )

    total_billed = sum(v.grand_total or 0 for v in visits)
    total_paid = sum(min(float(v.paid_amount or 0), float(v.grand_total or 0)) for v in visits)
    outstanding = sum(v.balance_due or 0 for v in visits)

    visit_rows = []
    for v in visits:
        doctor = db.query(User).filter(User.id == v.doctor_id).first()
        dept = db.query(Department).filter(Department.id == v.department_id).first()
        visit_rows.append({
            "visit_id": v.id,
            "bill_number": v.bill_number,
            "token_number": v.token_number,
            "visit_date": v.visit_date.isoformat() if v.visit_date else None,
            "doctor_name": appointment_service._doctor_label(db, doctor, v.department_id) if doctor else "Doctor not available",
            "department": dept.name if dept else None,
            "grand_total": v.grand_total,
            "paid_amount": v.paid_amount,
            "balance_due": v.balance_due,
            "payment_status": v.payment_status,
            "status": v.status,
        })

    has_active_ipd_admission = (
        db.query(IpdAdmission.id)
        .filter(
            IpdAdmission.patient_id == patient_id,
            IpdAdmission.status == "admitted",
        )
        .first()
        is not None
    )

    return {
        "patient": PatientOut.model_validate(patient),
        "has_active_ipd_admission": has_active_ipd_admission,
        "summary": {
            "total_visits": len(visits),
            "total_billed": round(total_billed, 2),
            "total_paid": round(total_paid, 2),
            "outstanding": round(outstanding, 2),
        },
        "visits": visit_rows,
    }


def update_patient(db: Session, patient_id: int, data: PatientUpdate) -> PatientOut:
    patient = h.get_patient(db, patient_id)
    updates = data.model_dump(exclude_unset=True)

    if "phone" in updates and updates["phone"] != patient.phone:
        if db.query(Patient).filter(Patient.phone == updates["phone"], Patient.id != patient_id).first():
            raise HTTPException(status_code=409, detail="Phone number already in use")

    if "aadhaar_number" in updates:
        updates["aadhaar_number"] = h.normalize_aadhaar(updates["aadhaar_number"])
    if "aadhaar_number" in updates and updates["aadhaar_number"] != patient.aadhaar_number:
        dup = db.query(Patient).filter(
            Patient.aadhaar_number == updates["aadhaar_number"],
            Patient.id != patient_id,
            Patient.is_active.is_(True),
        ).first()
        if dup:
            raise HTTPException(status_code=409, detail="Aadhaar number already in use")

    if "gender" in updates:
        updates["gender"] = gender_code_to_label(updates.pop("gender"))

    for key, value in updates.items():
        setattr(patient, key, value)

    db.commit()
    db.refresh(patient)
    return PatientOut.model_validate(patient)


def delete_patient(db: Session, patient_id: int) -> dict:
    patient = h.get_patient(db, patient_id)
    patient.is_active = False
    db.commit()
    return {"message": "Patient deactivated", "patient_uid": patient.patient_uid}


def build_invoice(db: Session, visit_id: int) -> dict:
    visit, patient, doctor, dept = h.get_visit_with_relations(db, visit_id)
    items = h.list_bill_items(db, visit_id)
    if not items:
        items_data = [
            {"description": "Registration Fee", "qty": 1, "unit_price": visit.registration_fee, "amount": visit.registration_fee},
            {"description": "Consultation", "qty": 1, "unit_price": visit.consultation_fee, "amount": visit.consultation_fee},
        ]
    else:
        items_data = [
            {"description": i.description, "qty": i.qty, "unit_price": i.unit_price, "amount": i.amount}
            for i in items
        ]

    history = h.payment_history_rows(db, visit_id)
    if not history and visit.paid_amount:
        history = [{
            "date": visit.paid_at.strftime("%d %b %Y") if visit.paid_at else "",
            "mode": visit.payment_mode,
            "ref": "—",
            "amount": visit.paid_amount,
        }]

    return {
        "hospital": hospital_settings_service.letterhead_for_tenant(db, visit.tenant_id),
        "bill_number": visit.bill_number,
        "token_number": visit.token_number,
        "visit_date": visit.visit_date.strftime("%d %b %Y") if visit.visit_date else "",
        "patient": {
            "name": h.display_name(patient.first_name, patient.last_name),
            "patient_id": patient.id,
            "patient_uid": patient.patient_uid,
            "phone": patient.phone,
            "address": patient.address,
        },
        "service": {
            "department": dept.name if dept else "",
            "doctor": h.display_name(doctor.first_name, doctor.last_name, prefix="Dr. ") if doctor else "",
        },
        "bill_items": items_data,
        "payment_history": history,
        "summary": {
            "subtotal": visit.subtotal,
            "gst_label": f"Tax ({int(visit.gst_percent)}% GST)",
            "gst_amount": visit.gst_amount,
            "grand_total": visit.grand_total,
            "amount_paid": visit.paid_amount or 0,
            "balance_due": visit.balance_due,
            "payment_mode": visit.payment_mode,
            "payment_status": visit.payment_status,
        },
    }


def _bills_query(db: Session, status, search, today_only, from_date, to_date):
    q = (
        db.query(OpdVisit, Patient)
        .join(Patient, OpdVisit.patient_id == Patient.id)
        .filter(OpdVisit.status != "cancelled")
    )
    if status:
        q = q.filter(OpdVisit.payment_status == status)
    if today_only:
        q = q.filter(OpdVisit.visit_date >= h.today_start_ist())
    if from_date:
        q = q.filter(OpdVisit.visit_date >= from_date)
    if to_date:
        q = q.filter(OpdVisit.visit_date <= to_date)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(
            (Patient.first_name.ilike(term))
            | (Patient.last_name.ilike(term))
            | (Patient.patient_uid.ilike(term))
            | (OpdVisit.bill_number.ilike(term))
            | (OpdVisit.token_number.ilike(term))
        )
    return q


def list_bills(
    db: Session,
    status: Optional[str] = None,
    search: Optional[str] = None,
    today_only: bool = False,
    from_date=None,
    to_date=None,
    page: int = 1,
    limit: int = 20,
    registered_by: Optional[int] = None,
) -> dict:
    # Self-heal: today's unpaid appointments without visits get pending bills
    # so Billing list + Collect Payment stay in sync with Appointments.
    if registered_by is not None:
        ensure_pending_appointment_bills(db, registered_by)

    q = _bills_query(db, status, search, today_only, from_date, to_date)
    totals_q = q.order_by(None)
    total, total_billed, total_outstanding = (
        totals_q.with_entities(
            func.count(OpdVisit.id),
            func.coalesce(func.sum(OpdVisit.grand_total), 0.0),
            func.coalesce(func.sum(OpdVisit.balance_due), 0.0),
        ).one()
    )
    total = int(total or 0)
    total_billed = float(total_billed or 0)
    total_outstanding = float(total_outstanding or 0)
    visit_ids = totals_q.with_entities(OpdVisit.id)
    total_collected = float(
        db.query(func.coalesce(func.sum(PaymentTransaction.amount), 0.0))
        .filter(PaymentTransaction.visit_id.in_(visit_ids))
        .scalar()
        or 0
    )

    rows = (
        q.order_by(OpdVisit.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    bills = [
        BillListItem(
            visit_id=visit.id,
            bill_number=visit.bill_number,
            token_number=visit.token_number,
            patient_id=patient.id,
            patient_uid=patient.patient_uid,
            patient_name=h.display_name(patient.first_name, patient.last_name),
            grand_total=visit.grand_total,
            paid_amount=visit.paid_amount,
            balance_due=visit.balance_due,
            payment_status=visit.payment_status,
            visit_date=visit.visit_date.isoformat() if visit.visit_date else None,
        )
        for visit, patient in rows
    ]

    rate = round((total_collected / total_billed * 100), 1) if total_billed else 0
    return {
        "summary": {
            "total_billed": round(total_billed, 2),
            "total_collected": round(total_collected, 2),
            "total_outstanding": round(total_outstanding, 2),
            "collection_rate_percent": rate,
        },
        "total": total,
        "page": page,
        "limit": limit,
        "bills": bills,
    }


def collect_payment(db: Session, visit_id: int, data: CollectPayment, recorded_by: int) -> dict:
    visit, patient, _, _ = h.get_visit_with_relations(db, visit_id)
    if visit.payment_status == "paid":
        raise HTTPException(status_code=400, detail="Bill is already fully paid")
    if data.paid_amount > visit.balance_due + 0.01:
        raise HTTPException(status_code=400, detail=f"Amount exceeds balance due ({visit.balance_due})")

    h.record_payment(db, visit, data.paid_amount, data.payment_mode, recorded_by, data.transaction_reference)
    # Link orphan visit → same-day appointment so receptionist + queue see paid status
    appointment_service.link_orphan_visit_to_appointment(db, visit)
    queue = enqueue_after_payment_with_notifications(db, visit, handled_by=recorded_by)
    if visit.payment_status in ("pending", "partial"):
        notify_opd_payment_pending(db, visit, created_by=recorded_by)
    db.commit()
    from Services.hospital_admin_email_service import dispatch_admin_emails

    dispatch_admin_emails(db)
    db.refresh(visit)

    payload = {
        "message": "Payment recorded",
        "bill_number": visit.bill_number,
        "patient_id": patient.id,
        "patient_uid": patient.patient_uid,
        "amount_paid": data.paid_amount,
        "total_paid": visit.paid_amount,
        "balance_due": visit.balance_due,
        "payment_status": visit.payment_status,
    }
    if queue:
        payload["queue_id"] = queue.id
        payload["queue_number"] = queue.token_number
        payload["appointment_id"] = visit.appointment_id
    return payload


def update_bill(
    db: Session,
    visit_id: int,
    data: BillUpdateRequest,
    *,
    allow_price_override: bool = False,
) -> dict:
    visit, patient, _, _ = h.get_visit_with_relations(db, visit_id)

    if visit.status == "cancelled":
        raise HTTPException(status_code=400, detail="Cannot update a cancelled bill")
    if visit.payment_status == "paid":
        raise HTTPException(status_code=400, detail="Cannot update a fully paid bill")

    updates = data.model_dump(exclude_unset=True)
    extra_items_raw = updates.pop("extra_items", "__unset__")
    pricing = opd_settings_service.get_pricing(db)

    new_dept = updates.get("department_id", visit.department_id)
    new_doc = updates.get("doctor_id", visit.doctor_id)
    if "department_id" in updates or "doctor_id" in updates:
        h.get_doctor_in_department(db, new_doc, new_dept)
        visit.department_id = new_dept
        visit.doctor_id = new_doc

    # Apply Admin pricing as source of truth (unless manual overrides are allowed).
    prev_reg = float(visit.registration_fee or 0)
    prev_consult = float(visit.consultation_fee or 0)
    prev_gst = float(visit.gst_percent or 0)
    client_reg = updates.get("registration_fee", prev_reg)
    registration_fee, consultation_fee, gst_percent = opd_settings_service.resolve_visit_fees(
        pricing,
        doctor_id=visit.doctor_id,
        department_id=visit.department_id,
        registration_fee=client_reg,
        allow_registration_waiver=allow_price_override,
    )
    doctor_or_dept_changed = "department_id" in updates or "doctor_id" in updates
    manual_ok = bool(pricing.allow_manual_price_entry) and allow_price_override
    if manual_ok:
        if "registration_fee" in updates:
            registration_fee = float(updates["registration_fee"])
        elif not doctor_or_dept_changed:
            registration_fee = prev_reg

        if "gst_percent" in updates:
            gst_percent = float(updates["gst_percent"])
        elif not doctor_or_dept_changed:
            gst_percent = prev_gst
        else:
            gst_percent = float(pricing.gst_percent)

        if "consultation_fee" in updates and pricing.consultation_enabled:
            consultation_fee = float(updates["consultation_fee"])
        elif not doctor_or_dept_changed:
            consultation_fee = prev_consult
    elif not doctor_or_dept_changed:
        # Keep the snapshot already on this open bill. Do not take the client's fee.
        registration_fee = prev_reg
        consultation_fee = prev_consult
        gst_percent = prev_gst
    # else doctor/department changed: resolved fees and hospital GST stand.

    visit.registration_fee = registration_fee
    visit.consultation_fee = consultation_fee
    visit.gst_percent = gst_percent

    # Capture existing extra lines before rebuild (when client did not send extras).
    prior_discount = 0.0
    for existing in h.list_bill_items(db, visit_id):
        if existing.description == "Discount":
            prior_discount = abs(float(existing.amount or 0))
    preserved_extras: List[dict] = []
    if extra_items_raw == "__unset__":
        existing_items = h.list_bill_items(db, visit_id)
        for item in existing_items:
            if item.description in ("Registration Fee", "Discount") or "Consultation" in (item.description or ""):
                continue
            preserved_extras.append(
                {
                    "description": item.description,
                    "qty": item.qty,
                    "unit_price": float(item.unit_price),
                }
            )

    db.query(BillItem).filter(BillItem.visit_id == visit_id).delete()
    doctor = db.query(User).filter(User.id == visit.doctor_id).first()
    h.save_default_bill_items(db, visit, doctor)

    if extra_items_raw != "__unset__":
        extras_source = [
            {
                "description": item["description"],
                "qty": item["qty"],
                "unit_price": item["unit_price"],
                "reason": item.get("reason"),
            }
            for item in (extra_items_raw or [])
        ]
        validated = opd_settings_service.validate_extra_bill_items(
            pricing,
            extras_source,
            strict=True,
            allow_custom_price=manual_ok,
        )
    else:
        validated = opd_settings_service.validate_extra_bill_items(
            pricing,
            preserved_extras,
            strict=False,
            allow_custom_price=True,
        )
    extra_subtotal = (
        h.save_extra_bill_items(db, visit.id, validated) if validated else 0.0
    )

    gross = visit.registration_fee + visit.consultation_fee + extra_subtotal
    if "discount_percent" in updates and float(updates["discount_percent"] or 0) > 0:
        discount_amount = round(gross * float(updates["discount_percent"]) / 100.0, 2)
    else:
        discount_amount = prior_discount
    discount_amount = min(discount_amount, round(gross, 2))
    subtotal = round(gross - discount_amount, 2)
    subtotal, gst_amount, grand_total = h.bill_totals_from_subtotal(subtotal, visit.gst_percent)
    if discount_amount > 0:
        db.add(
            BillItem(
                visit_id=visit.id,
                description="Discount",
                qty=1,
                unit_price=-discount_amount,
                amount=-discount_amount,
            )
        )
    visit.subtotal = subtotal
    visit.gst_amount = gst_amount
    visit.grand_total = grand_total

    paid = visit.paid_amount or 0
    visit.balance_due = round(max(grand_total - paid, 0), 2)
    if visit.balance_due <= 0:
        visit.payment_status = "paid"
    elif paid > 0:
        visit.payment_status = "partial"
    else:
        visit.payment_status = "pending"

    db.commit()
    db.refresh(visit)

    return {
        "message": "Bill updated successfully",
        "visit_id": visit.id,
        "bill_number": visit.bill_number,
        "patient_id": patient.id,
        "patient_uid": patient.patient_uid,
        "grand_total": visit.grand_total,
        "balance_due": visit.balance_due,
        "payment_status": visit.payment_status,
    }


def delete_bill(db: Session, visit_id: int, *, current_user: Optional[User] = None) -> dict:
    visit, _, _, _ = h.get_visit_with_relations(db, visit_id)

    if visit.status == "cancelled":
        raise HTTPException(status_code=400, detail="Bill already cancelled")

    if (visit.paid_amount or 0) > 0:
        if current_user is not None:
            from Services import opd_settings_service
            opd_settings_service.validate_paid_bill_cancellation(
                db, current_user=current_user,
            )
        else:
            raise HTTPException(
                status_code=400,
                detail="Cannot cancel bill with payments recorded",
            )

    visit.status = "cancelled"
    visit.payment_status = "cancelled"
    db.commit()

    return {
        "message": "Bill cancelled successfully",
        "visit_id": visit.id,
        "bill_number": visit.bill_number,
    }


def list_payment_history(
    db: Session,
    search: Optional[str] = None,
    payment_mode: Optional[str] = None,
    page: int = 1,
    limit: int = 20,
) -> dict:
    def _norm_mode(mode: Optional[str]) -> str:
        key = (mode or "").strip().lower()
        if key == "upi":
            return "upi"
        if key == "online":
            return "insurance"
        if key in {"cash", "card", "insurance"}:
            return key
        return key or "cash"

    q = (
        db.query(PaymentTransaction, OpdVisit, Patient)
        .join(OpdVisit, PaymentTransaction.visit_id == OpdVisit.id)
        .join(Patient, OpdVisit.patient_id == Patient.id)
        .filter(OpdVisit.status != "cancelled")
        .order_by(PaymentTransaction.paid_at.desc())
    )
    if search and search.strip():
        term = f"%{search.strip()}%"
        full_name = func.concat(
            Patient.first_name,
            " ",
            func.coalesce(Patient.last_name, ""),
        )
        q = q.filter(
            (Patient.first_name.ilike(term))
            | (Patient.last_name.ilike(term))
            | (full_name.ilike(term))
            | (Patient.patient_uid.ilike(term))
            | (cast(Patient.id, String).ilike(term))
            | (OpdVisit.bill_number.ilike(term))
            | (PaymentTransaction.transaction_reference.ilike(term))
        )

    # Summary always from all search matches (not mode filter) so cards stay consistent.
    all_rows = q.all()
    by_mode: dict[str, float] = {"cash": 0.0, "upi": 0.0, "card": 0.0, "insurance": 0.0}
    total_collected = 0.0
    for t, _, _ in all_rows:
        amount = float(t.amount or 0)
        total_collected += amount
        mode = _norm_mode(t.payment_mode)
        by_mode[mode] = by_mode.get(mode, 0.0) + amount

    filtered = all_rows
    if payment_mode:
        want = _norm_mode(payment_mode)
        filtered = [
            row for row in all_rows if _norm_mode(row[0].payment_mode) == want
        ]

    page_rows = filtered[(page - 1) * limit : page * limit]
    return {
        "summary": {
            "total_collected": round(total_collected, 2),
            "cash": round(by_mode.get("cash", 0), 2),
            "upi": round(by_mode.get("upi", 0), 2),
            "card": round(by_mode.get("card", 0), 2),
            "insurance": round(by_mode.get("insurance", 0), 2),
            "transaction_count": len(all_rows),
        },
        "total": len(filtered),
        "page": page,
        "limit": limit,
        "payments": [
            {
                "id": t.id,
                "patient_id": p.id,
                "patient_name": h.display_name(p.first_name, p.last_name),
                "patient_uid": p.patient_uid,
                "bill_number": v.bill_number,
                "date": t.paid_at.isoformat() if t.paid_at else None,
                "mode": _norm_mode(t.payment_mode),
                "amount": t.amount,
                "reference": t.transaction_reference,
                "bill_status": v.payment_status,
                "visit_id": v.id,
            }
            for t, v, p in page_rows
        ],
    }


_DASHBOARD_RECENT_VISITS = 5
_DASHBOARD_RECENT_PATIENTS = 20
_DASHBOARD_TODAY_APPOINTMENTS = 8


def _today_billing_visits_query(db: Session):
    """Today's OPD visits with patient/doctor/department — shared by list + dashboard."""
    return (
        db.query(OpdVisit, Patient, User, Department)
        .join(Patient, OpdVisit.patient_id == Patient.id)
        .outerjoin(User, OpdVisit.doctor_id == User.id)
        .outerjoin(Department, OpdVisit.department_id == Department.id)
        .filter(OpdVisit.visit_date >= h.today_start_ist())
        .order_by(OpdVisit.visit_date.asc())
    )


def _queue_visit_from_row(v: OpdVisit, p: Patient, d: Optional[User], dept: Optional[Department]) -> QueueVisitItem:
    return QueueVisitItem(
        visit_id=v.id,
        token_number=v.token_number,
        bill_number=v.bill_number,
        visit_date=v.visit_date.isoformat() if v.visit_date else None,
        patient_id=p.id,
        patient_uid=p.patient_uid,
        patient_name=h.display_name(p.first_name, p.last_name),
        doctor_name=h.display_name(d.first_name, d.last_name, prefix="Dr. ") if d else None,
        department=dept.name if dept else None,
        status=v.status,
        payment_status=v.payment_status,
        grand_total=v.grand_total,
        payment_mode=v.payment_mode,
    )


def _today_bills_aggregates(db: Session) -> tuple[int, float, int]:
    """Today's non-cancelled bills: count, collected (ledger), pending-payment count."""
    today = h.today_start_ist()
    today_filter = (
        OpdVisit.visit_date >= today,
        OpdVisit.status != "cancelled",
    )
    bills_count, pending_payments = (
        db.query(
            func.count(OpdVisit.id),
            func.coalesce(
                func.sum(case((OpdVisit.balance_due > 0.01, 1), else_=0)),
                0,
            ),
        )
        .filter(*today_filter)
        .one()
    )
    collected = (
        db.query(func.coalesce(func.sum(PaymentTransaction.amount), 0.0))
        .join(OpdVisit, PaymentTransaction.visit_id == OpdVisit.id)
        .filter(*today_filter)
        .scalar()
    )
    return int(bills_count or 0), round(float(collected or 0), 2), int(pending_payments or 0)


def _recent_patients_for_dashboard(db: Session) -> list[DashboardRecentPatient]:
    rows = (
        db.query(Patient)
        .filter(
            Patient.is_active.is_(True),
            Patient.registration_source == RegistrationSource.OPD,
        )
        .order_by(Patient.id.desc())
        .limit(_DASHBOARD_RECENT_PATIENTS)
        .all()
    )

    return [
        DashboardRecentPatient(
            id=p.id,
            patient_uid=p.patient_uid,
            name=h.display_name(p.first_name, p.last_name),
            phone=p.phone,
            registration_source=p.registration_source,
            created_at=p.created_at.isoformat() if p.created_at else None,
        )
        for p in rows
    ]
    return [
        DashboardRecentPatient(
            id=p.id,
            patient_uid=p.patient_uid,
            name=h.display_name(p.first_name, p.last_name),
            phone=p.phone,
            registration_source=p.registration_source,
            created_at=p.created_at.isoformat() if p.created_at else None,
        )
        for p in rows
    ]


def get_dashboard(db: Session) -> OpdDashboardResponse:
    today = h.today_start_ist()
    visits_today = db.query(func.count(OpdVisit.id)).filter(OpdVisit.visit_date >= today).scalar() or 0
    patients_total = (
            db.query(func.count(Patient.id))
            .filter(
                Patient.is_active.is_(True),
                Patient.registration_source == RegistrationSource.OPD,
            )
            .scalar() or 0
    )
    pending_bills = (
        db.query(func.count(OpdVisit.id))
        .filter(OpdVisit.payment_status.in_(["pending", "partial"]))
        .scalar()
        or 0
    )
    appointments_today = (
        db.query(func.count(Appointment.id))
        .filter(
            Appointment.scheduled_at >= today,
            Appointment.status == AppointmentStatus.scheduled,
        )
        .scalar()
        or 0
    )

    recent_rows = _today_billing_visits_query(db).limit(_DASHBOARD_RECENT_VISITS).all()
    today_bills_count, today_collected, today_pending_payments = _today_bills_aggregates(db)

    return OpdDashboardResponse(
        visits_today=int(visits_today),
        patients_total=int(patients_total),
        pending_bills=int(pending_bills),
        appointments_today=int(appointments_today),
        recent_visits=[_queue_visit_from_row(*row) for row in recent_rows],
        today_collected=today_collected,
        today_bills_count=today_bills_count,
        today_pending_payments=today_pending_payments,
        recent_patients=_recent_patients_for_dashboard(db),
        today_appointments=appointment_service.preview_today_appointments(
            db, limit=_DASHBOARD_TODAY_APPOINTMENTS
        ),
    )


def fetch_today_billing_visits(db: Session) -> BillingVisitsTodayResponse:
    """Today's OPD visits (billing counter list). Not patient_queue / receptionist queue."""
    rows = _today_billing_visits_query(db).all()
    visits = [_queue_visit_from_row(*row) for row in rows]
    return BillingVisitsTodayResponse(total=len(visits), visits=visits)


def fetch_today_queue(db: Session) -> QueueResponse:
    """Backward-compatible alias — prefer fetch_today_billing_visits()."""
    payload = fetch_today_billing_visits(db)
    return QueueResponse(total=payload.total, visits=payload.visits)


def search_patient_by_phone(db: Session, phone: str) -> dict:
    patient = db.query(Patient).filter(Patient.phone == phone, Patient.is_active.is_(True)).first()
    if not patient:
        return {"found": False, "message": "New patient. Please register."}
    return {
        "found": True,
        "patient_id": patient.id,
        "patient_uid": patient.patient_uid,
        "name": h.display_name(patient.first_name, patient.last_name),
        "phone": patient.phone,
        "blood_group": patient.blood_group,
        "gender": patient.gender,
        "aadhaar": patient.aadhaar_number,
    }
