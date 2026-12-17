# Prioritized static findings

Fewer rows means duplicate API hits were grouped. It does not mean the backend is safer.

| Priority | Kind | Schema or location | Affected APIs | Confidence |
|---|---|---|---|---|
| low | missing_success_content_schema | `missing_success_content_schema`  | 1 | heuristic |
| low | number_without_bounds | `ActiveDepartmentUpdate` department_id | 1 | heuristic |
| low | number_without_bounds | `AppointmentCreate` department_id | 1 | heuristic |
| low | number_without_bounds | `AppointmentCreate` doctor_id | 1 | heuristic |
| low | number_without_bounds | `AppointmentCreate` patient_id | 1 | heuristic |
| low | number_without_bounds | `BedBulkCreate` count | 1 | heuristic |
| low | number_without_bounds | `BedBulkCreate` pad_width | 1 | heuristic |
| low | number_without_bounds | `BedBulkCreate` start_number | 1 | heuristic |
| low | number_without_bounds | `Body_upload_public_document_requests_uploads_post` item_id | 1 | heuristic |
| low | number_without_bounds | `ChecklistItemUpdate` items[].id | 1 | heuristic |
| low | number_without_bounds | `CollectPayment` paid_amount | 1 | heuristic |
| low | number_without_bounds | `DispenseItemRequest` items[].prescription_item_id | 1 | heuristic |
| low | number_without_bounds | `DispenseItemRequest` items[].quantity_dispensed | 1 | heuristic |
| low | number_without_bounds | `DocumentTypeCreate` display_order | 1 | heuristic |
| low | number_without_bounds | `GenerateBillRequest` department_id | 1 | heuristic |
| low | number_without_bounds | `GenerateBillRequest` doctor_id | 1 | heuristic |
| low | number_without_bounds | `GenerateBillRequest` patient_id | 1 | heuristic |
| low | number_without_bounds | `IpdAdmitRequest` bed_id | 1 | heuristic |
| low | number_without_bounds | `IpdAdmitRequest` patient_id | 1 | heuristic |
| low | number_without_bounds | `IpdCareTeamAddRequest` department_id | 1 | heuristic |
| low | number_without_bounds | `IpdCareTeamAddRequest` doctor_id | 1 | heuristic |
| low | number_without_bounds | `IpdCollectPaymentRequest` amount | 1 | heuristic |
| low | number_without_bounds | `IpdDoctorVisitCreate` doctor_id | 1 | heuristic |
| low | number_without_bounds | `IpdGenerateBillRequest` admission_id | 1 | heuristic |
| low | number_without_bounds | `IpdGenerateBillRequest` amount_received | 1 | heuristic |
| low | number_without_bounds | `IpdInsurancePaymentIn` amount | 2 | heuristic |
| low | number_without_bounds | `IpdTransferBedRequest` new_bed_id | 1 | heuristic |
| low | number_without_bounds | `MedicationAdministrationCreate` prescription_item_id | 1 | heuristic |
| low | number_without_bounds | `OpdVisitCreate` department_id | 1 | heuristic |
| low | number_without_bounds | `OpdVisitCreate` doctor_id | 1 | heuristic |
| low | number_without_bounds | `OpdVisitCreate` patient_id | 1 | heuristic |
| low | number_without_bounds | `PatientBookAppointment` department_id | 1 | heuristic |
| low | number_without_bounds | `PatientBookAppointment` doctor_id | 1 | heuristic |
| low | number_without_bounds | `PatientPayAppointment` paid_amount | 1 | heuristic |
| low | number_without_bounds | `PatientPayVisit` paid_amount | 1 | heuristic |
| low | number_without_bounds | `PatientRegisterRequest` department_id | 2 | heuristic |
| low | number_without_bounds | `PatientRegisterRequest` doctor_id | 2 | heuristic |
| low | number_without_bounds | `RecordPayment` amount | 1 | heuristic |
| low | number_without_bounds | `SaveConsultationRequest` appointment_id | 1 | heuristic |
| low | number_without_bounds | `Schemas__lab_test_schema__LabTestCreate` department_id | 1 | heuristic |
| low | number_without_bounds | `ShiftHandoverPatientCreate` patients[].patient_id | 1 | heuristic |
| low | number_without_bounds | `UserCreate` role_id | 1 | heuristic |
| low | string_without_max_length | `AccountantPasswordChange` current_password | 1 | heuristic |
| low | string_without_max_length | `ActiveDepartmentUpdate` module_key | 1 | heuristic |
| low | string_without_max_length | `AppointmentCreate` appointment_type | 1 | heuristic |
| low | string_without_max_length | `AppointmentCreate` scheduled_at | 1 | heuristic |
| low | string_without_max_length | `BedBulkCreate` prefix | 1 | heuristic |
| low | string_without_max_length | `BedBulkCreate` ward_name | 1 | heuristic |
| low | string_without_max_length | `BedCreate` bed_number | 1 | heuristic |
| low | string_without_max_length | `BedCreate` ward_name | 1 | heuristic |
| low | string_without_max_length | `Body_upload_admin_profile_image_admin_profile_image_post` file | 1 | heuristic |
| low | string_without_max_length | `Body_upload_doctor_profile_image_doctor_profile_image_post` file | 1 | heuristic |
| low | string_without_max_length | `Body_upload_document_platform_legal_cases__case_id__documents_post` category | 1 | heuristic |
| low | string_without_max_length | `Body_upload_document_platform_legal_cases__case_id__documents_post` file | 1 | heuristic |
| low | string_without_max_length | `Body_upload_ipd_profile_image_ipd_profile_image_post` file | 1 | heuristic |
| low | string_without_max_length | `Body_upload_lab_report_file_lab_orders__order_id__upload_file_post` file | 1 | heuristic |
| low | string_without_max_length | `Body_upload_lab_technician_profile_image_lab_profile_image_post` file | 1 | heuristic |
| low | string_without_max_length | `Body_upload_manager_profile_image_manager_profile_image_post` file | 1 | heuristic |
| low | string_without_max_length | `Body_upload_my_report_patient_reports_uploads_post` file | 1 | heuristic |
| low | string_without_max_length | `Body_upload_my_report_patient_reports_uploads_post` title | 1 | heuristic |
| low | string_without_max_length | `Body_upload_nurse_profile_image_nurse_profile_image_post` file | 1 | heuristic |
| low | string_without_max_length | `Body_upload_opd_billing_profile_image_opd_profile_image_post` file | 1 | heuristic |
| low | string_without_max_length | `Body_upload_pharmacist_profile_image_pharmacy_profile_image_post` file | 1 | heuristic |
| low | string_without_max_length | `Body_upload_photo_crm_account_profile_photo_post` file | 1 | heuristic |
| low | string_without_max_length | `Body_upload_photo_legal_finance_account_profile_photo_post` file | 1 | heuristic |
| low | string_without_max_length | `Body_upload_photo_platform_account_profile_photo_post` file | 1 | heuristic |
| low | string_without_max_length | `Body_upload_photo_platform_admin_profile_photo_post` file | 1 | heuristic |
| low | string_without_max_length | `Body_upload_public_document_requests_uploads_post` file | 1 | heuristic |
| low | string_without_max_length | `Body_upload_receptionist_profile_image_receptionist_profile_image_post` file | 1 | heuristic |
| low | string_without_max_length | `ChangePasswordRequest` current_password | 1 | heuristic |
| low | string_without_max_length | `CollectPayment` payment_mode | 1 | heuristic |
| low | string_without_max_length | `CrmPasswordChange` current_password | 1 | heuristic |
| low | string_without_max_length | `DocumentTypeCreate` requirement_type | 1 | heuristic |
| low | string_without_max_length | `ExtraBillItem` extra_items[].description | 1 | heuristic |
| low | string_without_max_length | `ForgotPasswordRequest` email | 1 | heuristic |
| low | string_without_max_length | `ForgotPasswordVerifyRequest` email | 1 | heuristic |
| low | string_without_max_length | `GenerateBillRequest` payment_mode | 1 | heuristic |
| low | string_without_max_length | `HospitalModuleChange` modules[].key | 1 | heuristic |
| low | string_without_max_length | `IpdBillItemIn` extra_items[].description | 1 | heuristic |
| low | string_without_max_length | `IpdBillItemIn` extra_items[].item_type | 1 | heuristic |
| low | string_without_max_length | `IpdCollectPaymentRequest` payment_mode | 1 | heuristic |
| low | string_without_max_length | `LeadAgree` billing_cycle | 1 | heuristic |
| low | string_without_max_length | `LeadAgree` plan | 1 | heuristic |
| low | string_without_max_length | `LeadClose` reason | 1 | heuristic |
| low | string_without_max_length | `LeadContact` method | 1 | heuristic |
| low | string_without_max_length | `LeadContact` outcome | 1 | heuristic |
| low | string_without_max_length | `LeadCreate` hospital_type | 1 | heuristic |
| low | string_without_max_length | `LeadCreate` priority | 1 | heuristic |
| low | string_without_max_length | `LeadCreate` source | 1 | heuristic |
| low | string_without_max_length | `LeadFollowUp` follow_up_date | 1 | heuristic |
| low | string_without_max_length | `LegalFinancePasswordChange` current_password | 1 | heuristic |
| low | string_without_max_length | `NurseShiftBedAllocationBulkCreate` shift_date | 1 | heuristic |
| low | string_without_max_length | `NurseShiftBedAllocationCreate` shift_date | 1 | heuristic |
| low | string_without_max_length | `NurseWorkforceRosterCreate` roster_date | 1 | heuristic |
| low | string_without_max_length | `NurseWorkforceRosterCreate` status | 1 | heuristic |
| low | string_without_max_length | `NurseWorkforceShiftCreate` end_time | 1 | heuristic |
| low | string_without_max_length | `NurseWorkforceShiftCreate` start_time | 1 | heuristic |
| low | string_without_max_length | `PatientBookAppointment` scheduled_at | 1 | heuristic |
| low | string_without_max_length | `PatientPayAppointment` payment_mode | 1 | heuristic |
| low | string_without_max_length | `PatientPayVisit` payment_mode | 1 | heuristic |
| low | string_without_max_length | `PatientSelfRegister` date_of_birth | 1 | heuristic |
| low | string_without_max_length | `PatientSelfRegister` email | 1 | heuristic |
| low | string_without_max_length | `PermissionCreate` name | 1 | heuristic |
| low | string_without_max_length | `PlatformAdminPasswordChange` current_password | 1 | heuristic |
| low | string_without_max_length | `PlatformStaffCreate` email | 1 | heuristic |
| low | string_without_max_length | `PrescriptionCreate` diagnosis | 2 | heuristic |
| low | string_without_max_length | `PrescriptionItemCreate` items[].dosage | 2 | heuristic |
| low | string_without_max_length | `PrescriptionItemCreate` items[].frequency | 2 | heuristic |
| low | string_without_max_length | `PrescriptionItemCreate` items[].medicine_name | 2 | heuristic |
| low | string_without_max_length | `RecordPayment` method | 1 | heuristic |
| low | string_without_max_length | `RecordPayment` paid_at | 1 | heuristic |
| low | string_without_max_length | `RefreshTokenRequest` refresh_token | 1 | heuristic |
| low | string_without_max_length | `RegisterFromLead` address | 1 | heuristic |
| low | string_without_max_length | `RegisterFromLead` admin_password | 1 | heuristic |
| low | string_without_max_length | `RoleCreate` name | 1 | heuristic |
| low | string_without_max_length | `TenantRegisterRequest` address | 1 | heuristic |
| low | string_without_max_length | `TenantRegisterRequest` admin_email | 1 | heuristic |
| low | string_without_max_length | `TenantRegisterRequest` admin_password | 1 | heuristic |
| low | string_without_max_length | `TenantRegisterRequest` email | 1 | heuristic |
| low | string_without_max_length | `UserCreate` email | 1 | heuristic |
| low | string_without_max_length | `UserCreate` password | 1 | heuristic |
| low | string_without_max_length | `UserLogin` email | 1 | heuristic |
| low | string_without_max_length | `UserLogin` password | 1 | heuristic |
| medium | upload_handler_present | `upload_handler_present`  | 13 | heuristic |

## Categories

- Confirmed static patterns: 0
- Heuristic issues: 124
- Unresolved call sites: 6
- APIs with at least one unresolved project call: 6
- APIs with no test-name mention: 396

Dynamic error messages and business branches stay in each API's `static_exceptions` list inside `api_inventory.json`. They are not confirmed defects.
