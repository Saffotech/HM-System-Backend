from fastapi import FastAPI
from contextlib import asynccontextmanager

from sqlalchemy import inspect as sa_inspect
from sqlalchemy import text
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from Models.accountant_profile import AccountantProfile  # noqa: F401
from Models.platform_admin_profile import PlatformAdminProfile  # noqa: F401
from Models.crm_profile import CrmProfile  # noqa: F401
from Models.legal_finance_profile import LegalFinanceProfile  # noqa: F401
from Models.legal_case import LegalCase, ensure_legal_case_columns  # noqa: F401
from Models.subscription_invoice import SubscriptionInvoice  # noqa: F401
from Models.subscription_plan import SubscriptionPlan  # noqa: F401
from Models.tenant import (
    ensure_child_tenant_ids,
    ensure_subscription_columns,
    ensure_user_refresh_nonce,
    ensure_user_token_version,
)
from config import settings
from database import Base, SessionLocal, engine

# Models registered for create_all / metadata (import side-effect)
from Models import department, opd_billing, patient, role, user  # noqa: F401
from Models.password_reset_token import PasswordResetToken  # noqa: F401
from Models.module_access import TenantModuleSetting, UserModuleDepartment, UserModuleGrant  # noqa: F401
from Models.audit_log import AuditLog  # noqa: F401
from Models.lead import Lead, LeadActivity, ensure_activity_history_columns  # noqa: F401
from Models.hospital_settings import HospitalSettings  # noqa: F401
from Models.doctor_profile import DoctorProfile  # noqa: F401
from Models.nurse_profile import NurseProfile  # noqa: F401
from Models.receptionist_profile import ReceptionistProfile  # noqa: F401
from Models.lab_technician_profile import LabTechnicianProfile  # noqa: F401
from Models.opd_billing_profile import OpdBillingProfile  # noqa: F401
from Models.ipd import (  # noqa: F401
    IpdAdmission,
    IpdAdmissionCareTeam,
    IpdBill,
    IpdBillItem,
    IpdDoctorVisit,
    IpdPaymentTransaction,
)
from Models.ipd_profile import IpdProfile  # noqa: F401
from Models.pharmacist_profile import PharmacistProfile  # noqa: F401
from Models.admin_profile import AdminProfile  # noqa: F401
from Models.manager_profile import ManagerProfile  # noqa: F401
from Models.doctor_lab_test_order import LabTestOrder  # noqa: F401
from Models.lab_test import LabTest  # noqa: F401
from Models.doctor_patient_queue import PatientQueue  # noqa: F401
from Models.doctor_prescriptions import Prescription, PrescriptionItem  # noqa: F401
from Models.lab_result import LabResult, LabResultParameter  # noqa: F401
from Models.nurse_medication_administration import MedicationAdministration  # noqa: F401
from Models.nurse_nursing_notes import NursingNote  # noqa: F401
from Models.nurse_patient_vitals import PatientVitals  # noqa: F401
from Models.nurse_shift_handover import ShiftHandover, ShiftHandoverPatient  # noqa: F401
from Models.nurse_shift_bed_allocation import NurseShiftBedAllocation  # noqa: F401
from Models.nurse_shift_bed_allocation_history import (  # noqa: F401
    NurseShiftBedAllocationHistory,
)
from Models.nurse_workforce import (  # noqa: F401
    NurseWorkforceRoster,
    NurseWorkforceShift,
)
from Models.nurse_doctor_visit import NurseDoctorVisit  # noqa: F401
from Models.nurse_other_visit import PatientOtherVisit  # noqa: F401
from Models.pharmacy_dispensing import Dispensing, DispensingItem  # noqa: F401

from Routers import auth
from Routers.module_access_router import router as module_access_router
from Routers.admin_router import router as admin_router
from Routers.admin_profile_router import router as admin_profile_router
from Routers.manager_reports_router import router as manager_reports_router
from Routers.manager_router import router as manager_router
from Routers.manager_profile_router import router as manager_profile_router
from Routers.manager_notification_router import router as manager_notification_router
from Routers.manager_users_router import router as manager_users_router
from Routers.departments_router import router as departments_router
from Routers.doctor_appointment_router import router as appointments_router
from Routers.doctor_ipd_router import router as doctor_ipd_router
from Routers.doctor_consultation_router import router as consultation_router
from Routers.doctor_lab_test_router import router as lab_test_router
from Routers.lab_catalog_router import router as lab_catalog_router
from Routers.doctor_notification_router import router as doctor_notification_router
from Routers.doctor_patient_history_router import router as patient_router
from Routers.doctor_patient_clinical_router import router as doctor_patient_clinical_router
from Routers.doctor_patient_queue_router import router as patient_queue_router
from Routers.doctor_prescription_router import router as prescription_router
from Routers.doctor_profile_router import router as doctor_profile_router
from Routers.lab_router import router as lab_router
from Routers.nurse_dashboard_router import router as nurse_dashboard_router
from Routers.nurse_medication_administration_router import (
    router as medication_administration_router,
)
from Routers.nurse_nursing_notes_router import router as nurse_notes_router
from Routers.nurse_patient_vitals_router import router as nurse_vitals_router
from Routers.nurse_profile_router import router as nurse_profile_router
from Routers.nurse_notification_router import router as nurse_notification_router
from Routers.nurse_shift_handover_router import router as nurse_shift_handover_router
from Routers.nurse_shift_bed_allocation_router import (
    router as nurse_bed_allocation_router,
)
from Routers.nurse_workforce_router import router as nurse_workforce_router
from Routers.nurse_doctor_visit_router import router as nurse_doctor_visit_router
from Routers.nurse_other_visit_router import router as nurse_other_visit_router
from Routers.nurse_lab_report_router import router as nurse_lab_report_router
from Routers.doctor_patient_visit_router import router as doctor_patient_visit_router
from Routers.opd import router as opd_router
from Routers.patient_portal_router import router as patient_portal_router
from Routers.patient_reports_router import router as patient_reports_router
from Routers.patient_profile_router import router as patient_profile_router
from Routers.patient_billing_router import router as patient_billing_router
from Models.patient_uploaded_report import PatientUploadedReport  # noqa: F401
from Routers.ipd import router as ipd_router
from Routers.ipd_insurance_router import router as ipd_insurance_router
from Routers.ipd_profile_router import router as ipd_profile_router
from Routers.ipd_notification_router import router as ipd_notification_router
from Routers.pharmacy import router as pharmacy_router
from Routers.pharmacist_profile_router import router as pharmacist_profile_router
from Routers.pharmacist_notification_router import (
    router as pharmacist_notification_router,
)
from Routers.receptionist_router import router as receptionist_router
from Routers.receptionist_profile_router import router as receptionist_profile_router
from Routers.receptionist_notification_router import (
    router as receptionist_notification_router,
)
from Routers.lab_technician_profile_router import router as lab_technician_profile_router
from Routers.lab_technician_notification_router import (
    router as lab_technician_notification_router,
)
from Routers.opd_billing_profile_router import router as opd_billing_profile_router
from Routers.opd_billing_notification_router import (
    router as opd_billing_notification_router,
)
from Routers.roles import router as roles_router
from Routers.tenant_router import router as tenant_router
from Routers.public_hospital_router import router as public_hospital_router
from Routers.lead_router import router as lead_router
from Routers.registration_router import router as registration_router
from Routers.legal_case_router import router as legal_case_router
from Routers.invoice_router import router as invoice_router
from Routers.accountant_profile_router import router as accountant_profile_router
from Routers.plan_router import router as plan_router
from Routers.platform_admin_profile_router import router as platform_admin_profile_router
from Routers.crm_profile_router import router as crm_profile_router
from Routers.legal_finance_profile_router import router as legal_finance_profile_router
from Routers.crm_revenue_router import router as crm_revenue_router
from Routers.platform_report_router import router as platform_report_router
from Routers.platform_staff_router import router as platform_staff_router
from Email.Routers.email_router import router as email_router
from client_documents.Routers.document_type_router import router as document_type_router
from client_documents.Routers.document_request_router import router as document_request_router
from client_documents.Routers.public_document_router import router as public_document_router
from Email.Models.email_job import EmailJob  # noqa: F401
from client_documents.Models.models import (  # noqa: F401
    DocumentReviewHistory,
    DocumentType,
    DocumentUploadRequest,
    DocumentUploadRequestItem,
    TemporaryDocumentUpload,
)
import os
import Models.tenant_filter  # noqa: F401  registers hospital row filters
import logging
import threading

from Services.invoice_service import generate_renewal_invoices
from Services.plan_service import ensure_default_plans
from database import SessionLocal
import redis_client

logger = logging.getLogger(__name__)
_renewal_started = False


def _renewal_loop() -> None:
    while True:
        db = SessionLocal()
        try:
            generate_renewal_invoices(db)
            from Services.hospital_admin_email_service import (
                dispatch_admin_emails,
                queue_subscription_lifecycle_emails,
            )

            queue_subscription_lifecycle_emails(db)
            db.commit()
            dispatch_admin_emails(db)
        except Exception:
            db.rollback()
            logger.exception("Subscription renewal billing failed")
        finally:
            db.close()

        reminder_db = SessionLocal()
        try:
            from Services.hospital_admin_email_service import (
                dispatch_admin_emails,
                queue_appointment_reminders,
            )

            queue_appointment_reminders(reminder_db)
            reminder_db.commit()
            dispatch_admin_emails(reminder_db)
        except Exception:
            reminder_db.rollback()
            logger.exception("Appointment reminder emails failed")
        finally:
            reminder_db.close()
        threading.Event().wait(3600)


def start_renewal_billing() -> None:
    global _renewal_started
    if _renewal_started:
        return
    _renewal_started = True
    threading.Thread(target=_renewal_loop, name="subscription-renewal", daemon=True).start()


# Once Alembic owns the database, startup must not create tables that a
# pending migration is also responsible for. Empty databases still get the
# model schema so a developer can boot before the first migration command.
if not sa_inspect(engine).has_table("alembic_version"):
    Base.metadata.create_all(bind=engine)
ensure_activity_history_columns(engine)
ensure_subscription_columns(engine)
ensure_user_token_version(engine)
ensure_user_refresh_nonce(engine)
ensure_child_tenant_ids(engine)
ensure_legal_case_columns(engine)
_plan_db = SessionLocal()
try:
    ensure_default_plans(_plan_db)
finally:
    _plan_db.close()

@asynccontextmanager
async def lifespan(_app: FastAPI):
    redis_client.ping()
    yield
    redis_client.close_client()


app = FastAPI(title="Hospital Management API", lifespan=lifespan)

from http_errors import (  # noqa: E402
    ServerErrorGuard,
    install_openapi,
    module_access_denied_response,
    register_exception_handlers,
)

register_exception_handlers(app)

@app.middleware("http")
async def require_path_module(request, call_next):
    from dependencies import module_denied_detail

    db = SessionLocal()
    try:
        detail = module_denied_detail(db, request.headers.get("authorization"), request.url.path)
    finally:
        db.close()
    if detail:
        return module_access_denied_response(detail)
    return await call_next(request)


# Inside CORS and outside routing so uncaught errors still receive CORS headers.
app.add_middleware(ServerErrorGuard)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(module_access_router)
app.include_router(admin_router)
app.include_router(admin_profile_router)
app.include_router(manager_router)
app.include_router(manager_profile_router)
app.include_router(manager_notification_router)
app.include_router(manager_reports_router)
app.include_router(manager_users_router)
app.include_router(departments_router)
app.include_router(roles_router)
app.include_router(opd_router)
app.include_router(patient_portal_router)
app.include_router(patient_reports_router)
app.include_router(patient_profile_router)
app.include_router(patient_billing_router)
app.include_router(opd_billing_profile_router)
app.include_router(opd_billing_notification_router)
app.include_router(ipd_router)
app.include_router(ipd_insurance_router)
app.include_router(ipd_profile_router)
app.include_router(ipd_notification_router)
app.include_router(appointments_router)
app.include_router(doctor_ipd_router)
app.include_router(consultation_router)
app.include_router(patient_queue_router)
app.include_router(patient_router)
app.include_router(doctor_patient_clinical_router)
app.include_router(prescription_router)
app.include_router(lab_test_router)
app.include_router(lab_catalog_router)
app.include_router(doctor_profile_router)
app.include_router(doctor_notification_router)
app.include_router(nurse_dashboard_router)
app.include_router(nurse_profile_router)
app.include_router(nurse_notification_router)
app.include_router(nurse_vitals_router)
app.include_router(nurse_notes_router)
app.include_router(medication_administration_router)
app.include_router(nurse_shift_handover_router)
app.include_router(nurse_bed_allocation_router)
app.include_router(nurse_workforce_router)
app.include_router(nurse_doctor_visit_router)
app.include_router(nurse_other_visit_router)
app.include_router(nurse_lab_report_router)
app.include_router(doctor_patient_visit_router)
app.include_router(pharmacy_router)
app.include_router(pharmacist_profile_router)
app.include_router(pharmacist_notification_router)
app.include_router(lab_router)
app.include_router(lab_technician_profile_router)
app.include_router(lab_technician_notification_router)
app.include_router(tenant_router)
app.include_router(public_hospital_router)
app.include_router(lead_router)
app.include_router(registration_router)
app.include_router(legal_case_router)
app.include_router(invoice_router)
app.include_router(accountant_profile_router)
if os.getenv("DISABLE_BACKGROUND_WORKERS", "").lower() not in ("1", "true", "yes"):
    start_renewal_billing()
app.include_router(platform_staff_router)
app.include_router(plan_router)
app.include_router(platform_report_router)
app.include_router(platform_admin_profile_router)
app.include_router(crm_profile_router)
app.include_router(legal_finance_profile_router)
app.include_router(crm_revenue_router)
app.include_router(email_router)
app.include_router(document_type_router)
app.include_router(document_request_router)
app.include_router(public_document_router)
app.include_router(receptionist_router)
app.include_router(receptionist_profile_router)
app.include_router(receptionist_notification_router)

from client_documents.Services.document_storage_service import is_blocked_public_path


class GuardedUploads(StaticFiles):
    async def get_response(self, path: str, scope):
        if is_blocked_public_path(path):
            return Response(status_code=404)
        return await super().get_response(path, scope)


# Public assets only. Legal documents are rejected here and stored privately.
_uploads_dir = Path("uploads")
_uploads_dir.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", GuardedUploads(directory=str(_uploads_dir)), name="uploads")

from Email.Services.email_task_service import start_email_recovery
if os.getenv("DISABLE_BACKGROUND_WORKERS", "").lower() not in ("1", "true", "yes"):
    start_email_recovery()


@app.get("/")
def home():
    return {"message": "Hospital api running.."}


install_openapi(app)


@app.get("/health")
def health():
    database_ok = False
    probe = SessionLocal()
    try:
        probe.execute(text("SELECT 1"))
        database_ok = True
    except Exception:
        logger.exception("Database health check failed")
    finally:
        probe.close()
    return {
        "api": "ok",
        "database": "ok" if database_ok else "down",
        "redis": "ok" if redis_client.ping() else "down",
    }
