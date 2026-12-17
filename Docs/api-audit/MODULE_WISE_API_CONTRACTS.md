# Module contracts

Each link is the OpenAPI field contract for that router module. Success and error JSON for individual operations has not been copied from handlers yet.

The centralized error envelope in `SHARED_EXCEPTION_CONTRACTS.md` applies when the operation raises `HTTPException`, fails request validation, or hits `ServerErrorGuard`.

Successful response bodies are whatever the route returns today. Where the inventory column "Response model" is `none`, OpenAPI has no response schema for that success status.

| Module file | Router |
|---|---|
| [Routers_auth.md](modules/Routers_auth.md) | Authentication |
| [Routers_patient_portal_router.md](modules/Routers_patient_portal_router.md) | Patient portal |
| [Routers_patient_profile_router.md](modules/Routers_patient_profile_router.md) | Patient profile |
| [Routers_patient_reports_router.md](modules/Routers_patient_reports_router.md) | Patient reports |
| [Routers_patient_billing_router.md](modules/Routers_patient_billing_router.md) | Patient billing |
| [Routers_opd.md](modules/Routers_opd.md) | OPD |
| [Routers_ipd.md](modules/Routers_ipd.md) | IPD |
| [Routers_ipd_insurance_router.md](modules/Routers_ipd_insurance_router.md) | IPD insurance |
| [Routers_doctor_appointment_router.md](modules/Routers_doctor_appointment_router.md) | Doctor appointments |
| [Routers_pharmacy.md](modules/Routers_pharmacy.md) | Pharmacy |
| [Routers_lab_router.md](modules/Routers_lab_router.md) | Laboratory |
| [Routers_lead_router.md](modules/Routers_lead_router.md) | CRM leads |
| [Routers_module_access_router.md](modules/Routers_module_access_router.md) | Module access |
| [main.md](modules/main.md) | `/` and `/health` |
| [fastapi_applications.md](modules/fastapi_applications.md) | Swagger, ReDoc, OpenAPI |

The other files in `modules/` follow the same pattern, one file per Python router module. Their names match the inventory's router module with dots replaced by underscores.
