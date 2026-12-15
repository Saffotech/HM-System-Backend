"""OPD & billing API — routes only; logic in Services/."""
from datetime import date, datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session

from database import get_db
from Models.department import Department
from Models.user import User
from Schemas.opd_schema import (
    AppointmentCreate,
    AppointmentOut,
    AppointmentUpdate,
    BedBulkCreate,
    BedCreate,
    BedOut,
    BedUpdate,
    BillPreviewRequest,
    BillPreviewResponse,
    BillUpdateRequest,
    CollectPayment,
    GenerateBillRequest,
    OpdVisitCreate,
    PatientCreate,
    PatientRegisterRequest,
    BillingVisitsTodayResponse,
    OpdDashboardResponse,
    RegisterSuccessResponse,
    VisitSuccessResponse,
)
from Schemas.patient_schema import PatientOut, PatientUpdate
from Schemas.opd_settings_schema import OpdSettingsOut
from dependencies import PermissionChecker, get_current_user
from Services import appointment_service, bed_service, opd_service, opd_settings_service
from Services import opd_audit_service as opd_audit
from Services.audit_helpers import client_ip, user_agent
from Utils.deprecation import mark_deprecated

router = APIRouter(prefix="/opd", tags=["OPD-Billing"])


# ── Dashboard ─────────────────────────────────────────────────

@router.get("/dashboard", response_model=OpdDashboardResponse)
def dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("opd:view")),
):
    return opd_service.get_dashboard(db)


@router.get("/settings", response_model=OpdSettingsOut)
def get_opd_settings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker(
        "opd:view",
        "ipd:admission:create",
        "ipd:bill:view",
        "ipd:pricing",
    )),
):
    """Read-only hospital billing settings for OPD, and for IPD admit and billing."""
    return opd_settings_service.get_settings(db)


# ── Patients ──────────────────────────────────────────────────

@router.get("/patient/search")
def search_patient(
    phone: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("patients:view")),
):
    return opd_service.search_patient_by_phone(db, phone)


@router.get("/patients")
def list_patients(
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    for_bill_search: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("patients:view")),
):
    from Services.module_access_service import module_for_role
    from Services.role_policy import caller_role_name

    return opd_service.list_patients(
        db,
        search=search,
        page=page,
        limit=limit,
        for_bill_search=for_bill_search,
        ipd_existing_patient=module_for_role(caller_role_name(current_user)) == "ipd",
    )


@router.get("/patient/{patient_id}", response_model=PatientOut)
def get_patient(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("patients:view")),
):
    return PatientOut.model_validate(opd_service.get_patient_record(db, patient_id))


@router.get("/patient/{patient_id}/profile")
def patient_profile(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("patients:view")),
):
    return opd_service.get_patient_profile(db, patient_id)


@router.put("/patient/{patient_id}", response_model=PatientOut)
def update_patient(
    patient_id: int,
    data: PatientUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("patients:update")),
):
    result = opd_service.update_patient(db, patient_id, data)
    opd_audit.log_patient_update(
        db,
        actor=current_user,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
        patient_id=patient_id,
        result=result,
        changes=data.model_dump(exclude_unset=True),
    )
    return result


@router.delete("/patient/{patient_id}")
def delete_patient(
    patient_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("patients:delete")),
):
    opd_settings_service.assert_delete_allowed(
        db, current_user=current_user, kind="patient"
    )
    result = opd_service.delete_patient(db, patient_id)
    opd_audit.log_patient_delete(
        db,
        actor=current_user,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
        patient_id=patient_id,
        result=result,
    )
    return result


# ── Departments & doctors ─────────────────────────────────────

@router.get("/departments")
def get_departments(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("opd:view")),
):
    depts = db.query(Department).filter(Department.is_active.is_(True)).all()
    return [{"id": d.id, "name": d.name, "code": d.code} for d in depts]


@router.get("/doctors/department/{department_id}")
def doctors_by_department(
    department_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("opd:view")),
):
    return opd_service.list_department_doctors_with_fees(db, department_id)


# ── Billing preview & registration ────────────────────────────

@router.post("/bill/preview", response_model=BillPreviewResponse)
def preview_bill_fees(
    data: BillPreviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("billing:view")),
):
    return opd_service.build_bill_preview(db, data)


@router.post("/patient/preview-bill", response_model=BillPreviewResponse)
def preview_bill_register_body(
    data: PatientCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("billing:view")),
):
    return opd_service.build_bill_preview(
        db,
        BillPreviewRequest(
            registration_fee=data.registration_fee,
            consultation_fee=data.consultation_fee,
            gst_percent=data.gst_percent,
            doctor_id=data.doctor_id,
            department_id=data.department_id,
        ),
    )


@router.post("/patient/register", status_code=201, response_model=RegisterSuccessResponse)
def register_and_pay(
    data: PatientRegisterRequest,
    request: Request,
    payment_mode: str = "cash",
    pay_later: bool = False,
    amount_received: Optional[float] = None,
    transaction_reference: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("patients:create")),
):
    if not pay_later:
        opd_settings_service.validate_payment_mode(db, payment_mode=payment_mode)
    result = opd_service.register_new_patient(
        db,
        data,
        current_user.id,
        payment_mode,
        pay_later,
        amount_received,
        transaction_reference,
    )
    opd_audit.log_patient_register(
        db,
        actor=current_user,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
        result=result,
        payment_mode=payment_mode,
        pay_later=pay_later,
    )
    return result


@router.post("/visit", status_code=201, response_model=VisitSuccessResponse)
def create_visit_for_patient(
    data: OpdVisitCreate,
    request: Request,
    payment_mode: str = "cash",
    pay_later: bool = False,
    amount_received: Optional[float] = None,
    transaction_reference: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("opd:create")),
):
    if data.waive_registration_fee and not opd_settings_service._is_admin(current_user):
        raise HTTPException(
            status_code=403,
            detail="Waiving the registration fee requires an administrator.",
        )
    if not pay_later:
        opd_settings_service.validate_payment_mode(db, payment_mode=payment_mode)
    result = opd_service.create_visit_for_existing_patient(
        db,
        data,
        current_user.id,
        payment_mode,
        pay_later,
        amount_received,
        transaction_reference,
    )
    opd_audit.log_visit_create(
        db,
        actor=current_user,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
        result=result,
        payment_mode=payment_mode,
        pay_later=pay_later,
    )
    return result


@router.post("/bill/generate", status_code=201, response_model=VisitSuccessResponse)
def generate_bill(
    data: GenerateBillRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("billing:create")),
):
    if data.discount_percent and data.discount_percent > 0:
        opd_settings_service.validate_discount(
            db, current_user=current_user, discount_percent=data.discount_percent,
        )
    if not data.pay_later:
        try:
            opd_settings_service.validate_payment_mode(db, payment_mode=data.payment_mode)
        except HTTPException:
            opd_service.release_fresh_unbilled_appointment(db, data.appointment_id)
            raise
    is_admin = opd_settings_service._is_admin(current_user)
    result = opd_service.generate_bill(
        db,
        data,
        current_user.id,
        allow_exclude_consultation=is_admin,
        allow_manual_price=is_admin,
        allow_registration_waiver=is_admin,
    )
    opd_audit.log_bill_generate(
        db,
        actor=current_user,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
        result=result,
    )
    return result


@router.get("/visit/{visit_id}/invoice")
def get_invoice(
    visit_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("billing:view")),
):
    return opd_service.build_invoice(db, visit_id)


# ── Bills & payments ──────────────────────────────────────────

@router.get("/bills")
def list_bills(
    status: Optional[str] = Query(None, description="paid | partial | pending"),
    search: Optional[str] = None,
    today_only: bool = False,
    from_date: Optional[datetime] = None,
    to_date: Optional[datetime] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("billing:view")),
):
    return opd_service.list_bills(
        db,
        status=status,
        search=search,
        today_only=today_only,
        from_date=from_date,
        to_date=to_date,
        page=page,
        limit=limit,
        registered_by=current_user.id,
    )


@router.put("/bills/{visit_id}")
def update_bill(
    visit_id: int,
    data: BillUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("billing:update")),
):
    if data.discount_percent is not None and data.discount_percent > 0:
        opd_settings_service.validate_discount(
            db, current_user=current_user, discount_percent=data.discount_percent,
        )
    result = opd_service.update_bill(
        db,
        visit_id,
        data,
        allow_price_override=opd_settings_service._is_admin(current_user),
    )
    opd_audit.log_bill_update(
        db,
        actor=current_user,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
        visit_id=visit_id,
        result=result,
        changes=data.model_dump(exclude_unset=True),
    )
    return result


@router.delete("/bills/{visit_id}")
def delete_bill(
    visit_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("billing:delete")),
):
    opd_settings_service.assert_delete_allowed(
        db, current_user=current_user, kind="bill"
    )
    result = opd_service.delete_bill(db, visit_id, current_user=current_user)
    opd_audit.log_bill_delete(
        db,
        actor=current_user,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
        visit_id=visit_id,
        result=result,
    )
    return result


@router.post("/visit/{visit_id}/pay")
def collect_payment(
    visit_id: int,
    data: CollectPayment,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("billing:update")),
):
    opd_settings_service.validate_payment_mode(db, payment_mode=data.payment_mode)
    result = opd_service.collect_payment(db, visit_id, data, current_user.id)
    opd_audit.log_bill_pay(
        db,
        actor=current_user,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
        visit_id=visit_id,
        result=result,
        amount=float(data.paid_amount) if data.paid_amount is not None else None,
        payment_mode=data.payment_mode,
    )
    return result


@router.get("/payments/history")
def payment_history(
    search: Optional[str] = None,
    payment_mode: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("billing:view")),
):
    return opd_service.list_payment_history(db, search, payment_mode, page, limit)


@router.get(
    "/visits/today",
    response_model=BillingVisitsTodayResponse,
    summary="Today's OPD billing visits (not clinical queue)",
)
def today_billing_visits(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("opd:view")),
):
    """
    Lists today's **registered OPD visits** (bills, payment status, billing tokens).

    **Not** the doctor waiting-room queue. For live clinical queue use:
    - `GET /receptionist/today-queue`
    - `GET /receptionist/doctor-queue/{doctor_id}`
    """
    return opd_service.fetch_today_billing_visits(db)


@router.get(
    "/queue/today",
    response_model=BillingVisitsTodayResponse,
)
def today_queue(
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("opd:view")),
):
    mark_deprecated(response, "/opd/visits/today")
    return opd_service.fetch_today_billing_visits(db)


# ── Appointments ──────────────────────────────────────────────

@router.post("/appointments", status_code=201, response_model=AppointmentOut)
def book_appointment(
    data: AppointmentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("appointments:create")),
):
    result = appointment_service.create_appointment(db, data, current_user.id)
    opd_audit.log_appointment_create(
        db,
        actor=current_user,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
        result=result,
    )
    return result


@router.get("/appointments")
def list_appointments(
    patient_id: Optional[int] = Query(None, ge=1),
    doctor_id: Optional[int] = Query(None, ge=1),
    department_id: Optional[int] = Query(None, ge=1),
    status: Optional[str] = Query(None),
    list_filter: Optional[str] = Query(
        None,
        description="OPD appointment filter: all | scheduled | pending | completed | cancelled | bill_search",
    ),
    search: Optional[str] = Query(None, min_length=1),
    appointment_date: Optional[date] = Query(
        None, alias="date", description="Single calendar day (YYYY-MM-DD)"
    ),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    sort: Optional[str] = Query(
        "scheduled_at", description="Sort field (scheduled_at)"
    ),
    order: Optional[str] = Query(
        "desc", description="Sort order: asc | desc"
    ),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("appointments:view")),
):
    return appointment_service.list_appointments(
        db,
        patient_id=patient_id,
        doctor_id=doctor_id,
        department_id=department_id,
        status=status,
        list_filter=list_filter,
        search=search,
        appointment_date=appointment_date,
        date_from=date_from,
        date_to=date_to,
        sort=sort,
        order=order,
        page=page,
        limit=limit,
    )


@router.post(
    "/appointments/{appointment_id}/ensure-bill",
    status_code=201,
    response_model=VisitSuccessResponse,
)
def ensure_bill_for_appointment(
    appointment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("billing:create")),
):
    """Create (or return) the unpaid OPD bill linked to an appointment."""
    return opd_service.ensure_bill_for_appointment(db, appointment_id, current_user.id)


@router.patch("/appointments/{appointment_id}", response_model=AppointmentOut)
def update_appointment(
    appointment_id: int,
    data: AppointmentUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("appointments:update")),
):
    result = appointment_service.update_appointment(db, appointment_id, data)
    opd_audit.log_appointment_update(
        db,
        actor=current_user,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
        appointment_id=appointment_id,
        result=result,
        changes=data.model_dump(exclude_unset=True),
    )
    return result


@router.post("/appointments/{appointment_id}/cancel", response_model=AppointmentOut)
def cancel_appointment(
    appointment_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("appointments:update")),
):
    result = appointment_service.cancel_appointment(db, appointment_id)
    opd_audit.log_appointment_cancel(
        db,
        actor=current_user,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
        appointment_id=appointment_id,
        result=result,
    )
    return result


@router.delete("/appointments/{appointment_id}")
def delete_appointment(
    appointment_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("appointments:update")),
):
    opd_settings_service.assert_delete_allowed(
        db, current_user=current_user, kind="appointment"
    )
    result = appointment_service.delete_appointment(db, appointment_id)
    opd_audit.log_appointment_delete(
        db,
        actor=current_user,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
        appointment_id=appointment_id,
        result=result,
    )
    return result


@router.get("/appointments/doctor/{doctor_id}/slots")
def doctor_slots(
    doctor_id: int,
    department_id: int,
    date: str = Query(..., description="ISO date YYYY-MM-DD"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("appointments:view")),
):
    return appointment_service.doctor_availability(db, doctor_id, department_id, date)


# ── Beds (inventory only — assign / release / ward occupancy owned by IPD) ─

@router.get("/beds")
def list_beds(
    ward: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    status_filter: Literal["active", "inactive", "all"] = Query(
        "active",
        description="Inventory lifecycle. active, inactive, or all. Not occupancy.",
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("users:list")),
):
    """Admin Settings → OPD: bed inventory list (not IPD occupancy workflows)."""
    return bed_service.list_beds(
        db,
        ward=ward,
        status=status,
        search=search,
        status_filter=status_filter,
    )


@router.get("/beds/inventory-summary")
def beds_inventory_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("users:list")),
):
    """Admin Settings → OPD: ward bed counts."""
    return bed_service.ward_inventory_summary(db)


@router.post("/beds", response_model=BedOut, status_code=201)
def create_bed(
    data: BedCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("users:list")),
):
    """Admin: add one bed to inventory."""
    opd_settings_service.assert_admin_may_edit_bed_section(
        db, current_user, "bed_inventory"
    )
    return bed_service.create_bed(db, data)


@router.post("/beds/bulk", status_code=201)
def create_beds_bulk(
    data: BedBulkCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("users:list")),
):
    """Admin: add multiple beds to a ward (e.g. G-105..G-110)."""
    opd_settings_service.assert_admin_may_edit_bed_section(
        db, current_user, "bed_inventory"
    )
    return bed_service.create_beds_bulk(db, data)


@router.put("/beds/{bed_id}", response_model=BedOut)
def update_bed(
    bed_id: int,
    data: BedUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("users:list")),
):
    """Admin: rename / move an available bed."""
    opd_settings_service.assert_admin_may_edit_bed_section(db, current_user, "all_beds")
    return bed_service.update_bed(db, bed_id, data)


@router.delete("/beds/by-ward/{ward_name}")
def delete_ward(
    ward_name: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("users:list")),
):
    """Admin: delete a ward and all its beds (blocked if any bed is occupied)."""
    opd_settings_service.assert_admin_may_edit_bed_section(db, current_user, "wards")
    return bed_service.delete_ward(db, ward_name)


@router.patch("/beds/by-ward/{ward_name}/activate")
def activate_ward(
    ward_name: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("users:list")),
):
    """Admin: put every inactive bed in a ward back into inventory."""
    opd_settings_service.assert_admin_may_edit_bed_section(db, current_user, "wards")
    return bed_service.activate_ward(db, ward_name)


@router.delete("/beds/{bed_id}")
def delete_bed(
    bed_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("users:list")),
):
    """Admin: remove an available bed from inventory."""
    opd_settings_service.assert_admin_may_edit_bed_section(db, current_user, "all_beds")
    return bed_service.delete_bed(db, bed_id)


@router.patch("/beds/{bed_id}/activate")
def activate_bed(
    bed_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("users:list")),
):
    """Admin: put an inactive bed back into inventory."""
    opd_settings_service.assert_admin_may_edit_bed_section(db, current_user, "all_beds")
    return bed_service.activate_bed(db, bed_id)
