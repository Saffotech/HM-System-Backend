# IPD patient billing history

Read-only API for one patient’s IPD stays. The history page can call this instead of demo data. The frontend was not changed.

## Endpoint

`GET /ipd/patients/{patient_id}/billing-history`

Permission: `ipd:bill:history` (same as `GET /ipd/payments/history`).

The hospital comes from the logged-in user. `Models/tenant_filter.py` already limits `Patient`, `IpdAdmission`, `IpdBill`, `IpdPaymentTransaction`, `IpdAdmissionBilling`, and `IpdInsuranceClaim` to that hospital. A patient or admission from another hospital is returned as 404.

Query parameters:

| Name | Meaning |
|---|---|
| `admission_id` | Stay to show. Must belong to this patient. If omitted, the latest admission is used. |
| `record_type` | `bill`, `payment`, `charge`, or `insurance` |
| `search` | Bill number, receipt number, description, or reference |
| `from_date`, `to_date` | `YYYY-MM-DD`, inclusive, Asia/Kolkata |
| `status` | Display status such as `Paid`, `Partly paid`, `Outstanding`, `Received` |
| `page`, `limit` | History rows only. `limit` max 100 |

Filters and paging do not change `summary`.

## Money

For the selected admission, using final bills only (`IpdBill.status == "final"`):

- **Current total bill** = the live billing-screen total (`_detail_running_total`), including charges that are not on an invoice yet. This does not change the issued-invoice cards.
- **Total bill** (issued invoice total) = sum of `grand_total` (tax already inside that field).
- **Total paid** = sum of `paid_amount` on those bills. Each `IpdPaymentTransaction` is its own history row and is not added again.
- **Outstanding** = sum of `balance_due` on those bills.
- **Insurance covered** = `approved_amount` only when `claim_status` is `approved` or `settled`, and never more than the total bill. A pending claim stays in `insurance` and does not reduce the patient payable.
- **Patient payable** = total bill − insurance covered.

Draft and void bills are listed (`Draft`, `Cancelled`) and left out of the cards. Stored daily charges are listed as `charge` rows. They are not added to the total, because a generated invoice already contains those amounts. Their status is `Billed` when a final bill exists, otherwise `Unbilled`.

There is at most one `IpdInsuranceClaim` per admission. Insurance money received is the sum of `insurance_payments` on that claim. It is not treated as patient cash.

Receipt numbers use the existing form `IPD-RCPT-{id:05d}`. Bill numbers come from `IpdBill.bill_number`.

Gateway orders are not read. A successful online payment appears only after it has been stored on `IpdPaymentTransaction` and rolled into `paid_amount`. This endpoint does not create bills or payments.

Refunds and discounts are not separate ledger tables. A discount already inside `grand_total`, or a refund already applied to `paid_amount` and `balance_due`, is reflected. Anything that never updated those columns is not invented here.

## Code

- `Services/ipd_service.py` — `patient_billing_history`, `summarize_admission_bills`, `filter_billing_history_rows`
- `Routers/ipd.py` — route above
- `Schemas/ipd_schema.py` — `IpdBillingHistoryOut`

No migration.
