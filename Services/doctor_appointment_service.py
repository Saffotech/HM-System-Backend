from datetime import date

from fastapi import HTTPException
from sqlalchemy.orm import Session

from Models.opd_billing import Appointment, AppointmentStatus
from Models.ipd import IpdAdmission
from Services import doctor_helpers as h
from Services import opd_helpers
from Services.doctor_patient_queue_service import (
    complete_queue_for_appointment_if_exists,
)
from Services.queue_helpers import persist

# Doctor may complete or cancel. Past unconsulted are system-cancelled.
VALID_TRANSITIONS = {
    "scheduled": ["completed", "cancelled"],
    "completed": [],
    "cancelled": [],
    "no_show": [],
}


def mark_past_scheduled_as_cancelled(
    db: Session,
    *,
    as_of: date | None = None,
    commit: bool = True,
) -> int:
    """Past open (scheduled) appointments become cancelled after the day ends."""
    from Services.appointment_lifecycle_service import (
        mark_past_open_appointments_cancelled,
    )

    return mark_past_open_appointments_cancelled(db, as_of=as_of, commit=commit)


# Back-compat for older call sites / imports.
def mark_past_scheduled_as_no_show(
    db: Session,
    *,
    as_of: date | None = None,
    commit: bool = True,
) -> int:
    return mark_past_scheduled_as_cancelled(db, as_of=as_of, commit=commit)


def _doctor_appointments_query(db: Session, doctor_id: int):
    """Appointments for the doctor's active department. Excludes no_show."""
    from sqlalchemy import false

    from Models.user import User
    from Services.module_access_service import view_department_ids

    query = db.query(Appointment).filter(Appointment.status != AppointmentStatus.no_show)
    user = db.query(User).filter(User.id == doctor_id).first()
    if user is not None and user.tenant_id is not None:
        query = query.filter(Appointment.tenant_id == user.tenant_id)
    departments = view_department_ids(db, user, "doctor")
    from Services.role_policy import caller_role_name

    if user is not None and caller_role_name(user) == "doctor":
        query = query.filter(Appointment.doctor_id == doctor_id)
    if departments:
        query = query.filter(Appointment.department_id.in_(departments))
    else:
        query = query.filter(false())
    return query


def get_today_appointments_service(db: Session, doctor_id: int) -> list[dict]:
    try:
        mark_past_scheduled_as_no_show(db)
    except Exception:
        # Never block today's list if no-show backfill fails (enum/schema drift).
        db.rollback()
    today = opd_helpers.today_ist_date()
    rows = (
        _doctor_appointments_query(db, doctor_id)
        .filter(h.scheduled_on_date(today))
        .order_by(Appointment.scheduled_at.asc())
        .all()
    )
    opd_items = h.appointments_to_dicts(db, rows)
    opd_patient_ids = {item.get("patient_id") for item in opd_items if item.get("patient_id")}

    try:
        from Services.module_access_service import granted_department_id

        from sqlalchemy import false as sql_false

        from Models.user import User
        from Services.role_policy import caller_role_name

        department_id = granted_department_id(db, doctor_id, "doctor", "doctor")
        doctor_user = db.query(User).filter(User.id == doctor_id).first()
        primary_doctor = doctor_user is not None and caller_role_name(doctor_user) == "doctor"
        admission_filter = (
            IpdAdmission.department_id == department_id
            if department_id is not None
            else sql_false()
        )
        if primary_doctor:
            admission_filter = admission_filter & (IpdAdmission.doctor_id == doctor_id)
        if doctor_user is not None and doctor_user.tenant_id is not None:
            admission_filter = admission_filter & (IpdAdmission.tenant_id == doctor_user.tenant_id)
        admissions = (
            db.query(IpdAdmission)
            .filter(
                admission_filter,
                IpdAdmission.status == "admitted",
            )
            .order_by(IpdAdmission.admitted_at.desc())
            .all()
        )
        ipd_items = [
            item
            for item in h.admissions_to_dicts(
                db, admissions, use_dashboard_status=True
            )
            if item.get("patient_id") not in opd_patient_ids
        ]
    except Exception:
        db.rollback()
        ipd_items = []
    return opd_items + ipd_items


def get_appointment_by_id_service(db: Session, appointment_id: int, doctor_id: int) -> dict:
    apt = (
        _doctor_appointments_query(db, doctor_id)
        .filter(Appointment.id == appointment_id)
        .first()
    )
    if not apt:
        raise HTTPException(status_code=404, detail="Appointment not found")
    return h.with_nurse_names(db, [h.appointment_to_dict(db, apt)])[0]


def _status_value(status) -> str:
    return getattr(status, "value", status)


def update_appointment_status_service(
    db: Session,
    appointment_id: int,
    doctor_id: int,
    status: str,
) -> tuple[dict, str]:
    status = getattr(status, "value", status)
    if status == AppointmentStatus.no_show.value:
        raise HTTPException(
            status_code=400,
            detail="no_show is system-managed and cannot be set from the doctor API",
        )

    apt = (
        _doctor_appointments_query(db, doctor_id)
        .filter(Appointment.id == appointment_id)
        .with_for_update()
        .first()
    )
    if not apt:
        raise HTTPException(status_code=404, detail="Appointment not found")

    current = _status_value(apt.status)
    allowed = VALID_TRANSITIONS.get(current, [])
    if status not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot change appointment status from {current} to {status}",
        )

    if status == AppointmentStatus.completed.value:
        queue = complete_queue_for_appointment_if_exists(
            db,
            appointment_id,
            apt,
            updated_by=doctor_id,
        )
        if not queue:
            apt.status = status
            from Services.hospital_admin_email_service import queue_patient_event

            queue_patient_event(
                db,
                patient_id=apt.patient_id,
                job_type="opd_consultation_completed",
                template_name="opd/consultation_completed.html",
                subject="SaffoCare consultation completed",
                idempotency_key=f"opd_consultation:{apt.id}",
                details={"appointment_uid": apt.appointment_uid or ""},
            )
    else:
        apt.status = status
        if status == AppointmentStatus.cancelled.value and apt.cancelled_at is None:
            apt.cancelled_at = opd_helpers.now_ist()
            from Services.hospital_admin_email_service import queue_patient_event

            queue_patient_event(
                db,
                patient_id=apt.patient_id,
                job_type="appointment_cancelled",
                template_name="appointment/appointment_cancelled.html",
                subject="SaffoCare appointment cancelled",
                idempotency_key=f"appointment_cancelled:{apt.id}",
                details={"appointment_uid": apt.appointment_uid or "", "when": "", "doctor_name": ""},
            )

    persist(db)
    from Services.hospital_admin_email_service import dispatch_admin_emails

    dispatch_admin_emails(db)
    db.refresh(apt)
    return h.with_nurse_names(db, [h.appointment_to_dict(db, apt)])[0], current


def get_appointment_history_service(
    db: Session,
    doctor_id: int,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    page = max(int(page or 1), 1)
    page_size = min(max(int(page_size or 20), 1), 100)

    query = (
        _doctor_appointments_query(db, doctor_id)
        .filter(Appointment.status == AppointmentStatus.completed)
    )
    total = query.count()
    rows = (
        query.order_by(Appointment.scheduled_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    appointments = h.appointments_to_dicts(db, rows)
    return {
        "success": True,
        "message": "Appointment history fetched successfully",
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": appointments,
        # Legacy keys for existing doctor clients
        "total_appointments": total,
        "appointments": appointments,
    }


def get_appointments_by_date_service(
    db: Session,
    doctor_id: int,
    appointment_date: date,
) -> list[dict]:
    try:
        mark_past_scheduled_as_no_show(db)
    except Exception:
        db.rollback()
    rows = (
        _doctor_appointments_query(db, doctor_id)
        .filter(h.scheduled_on_date(appointment_date))
        .order_by(Appointment.scheduled_at.asc())
        .all()
    )
    return h.appointments_to_dicts(db, rows)
