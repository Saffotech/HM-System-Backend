# SaffoCare Cashfree payments

Sandbox only. Live mode is rejected in `payment_gateway/service/payment_service.py` (`_require_enabled`). Test orders send `_DUMMY_CUSTOMER` from `payment_gateway/service/payment_service.py`.

Online payment is limited to three existing bills:

- OPD visit (`opd_visit`)
- IPD bill (`ipd_bill`)
- Hospital subscription invoice (`subscription_invoice`), including the invoice created at hospital registration

Lab, pharmacy, appointment, and patient portal screens do not start online payments. Refund HTTP routes return 404 and do not change balances.

## Request path

1. The screen calls `PaymentCheckout` in `HM-frontend-Side/src/payments/components/PaymentCheckout.jsx`.
2. `usePayment` in `src/payments/hooks/usePayment.js` posts `{ billing_module, reference_id, amount, idempotency_key }`.
3. Hospital screens use `createPaymentOrder` in `src/payments/services/paymentApi.js` (`apiClient`).
4. Platform subscription screens use `createSubscriptionPaymentOrder` in `src/features/Platform Admin/shared/api/invoiceApi.js` (`platformApi`), because that portal keeps a different access token.
5. `POST /payments/orders` is `create_payment_order` in `payment_gateway/routers/payment_router.py`.
6. `create_order` in `payment_gateway/service/payment_service.py` checks `PAYMENT_ENABLED` and `PAYMENT_MODE=test`.
7. `quote_bill` loads the OPD visit, IPD bill, or subscription invoice and reads the outstanding balance from that row. The browser amount cannot exceed it. Subscription orders must equal the full balance, matching `Services/invoice_service.py` `record_payment`.
8. A second open order for the same bill returns 409.
9. `get_provider` in `payment_gateway/providers/provider_factory.py` builds `CashfreeProvider`.
10. The order row is saved first with provider order id `sc{id}`. `CashfreeProvider.create_order` calls `POST {CASHFREE_BASE_URL}/orders` with API version `2025-01-01`.
11. The response `payment_session_id` is stored and returned. The secret key stays on the server.
12. `openCashfreeCheckout` in `src/payments/providers/CashfreeCheckout.jsx` loads the Cashfree JS SDK and opens sandbox checkout.
13. Closing the checkout does not mark the bill paid. `usePayment` then calls `POST /payments/orders/{id}/verify`.
14. `verify_order` calls `apply_provider_state`, which loads the order with a row lock, fetches the Cashfree order and its payments, and accepts a capture only when amount, currency, and merchant account match.
15. `_capture_payment` inserts one `gateway_payment_attempts` row. The unique key is provider plus provider payment id, so the same capture cannot post twice.
16. `_post_ledger` writes the existing financial record and queues the existing receipt email. `apply_provider_state` then commits and calls `dispatch_admin_emails`.

## Where each bill is updated

OPD, `_post_ledger` when `billing_module == "opd_visit"`:

- `Services/opd_helpers.py` `record_payment` adds `payment_transactions`, updates `paid_amount`, `balance_due`, and `payment_status`, and queues `opd_payment_receipt` with idempotency key `opd_receipt:{transaction id}`.
- `appointment_service.link_orphan_visit_to_appointment` and `enqueue_after_payment_with_notifications` run, same as desk collection in `Services/opd_service.py` `collect_payment`.
- Partial amounts are allowed when they are greater than zero and not above `balance_due`.

IPD, same function when `billing_module == "ipd_bill"`:

- Inserts `ipd_payment_transactions` and updates `ipd_bills.paid_amount`, `balance_due`, and `payment_status`.
- Queues `ipd_payment_receipt` with key `ipd_receipt:{transaction id}`.
- Partial amounts follow the same outstanding-balance rule as the IPD collect form.
- The button is shown only when an open bill id already exists (`IpdBillPreviewPage` and `DischargeWizard`). Generating the bill still uses the existing IPD actions.

Subscription, same function when `billing_module == "subscription_invoice"`:

- Sets the invoice to `Paid`, `payment_amount`, `method` (`UPI` or `Card`), `reference`, `paid_at`, and `recorded_by`.
- Calls `queue_payment_emails` in `Services/hospital_admin_email_service.py`.
- A second capture with the same provider reference does not send another receipt.

Offline cash, card, UPI reference, cheque, and insurance still use the old collect and record-payment actions. Online UPI is a verified gateway payment. A typed UPI reference on the old form is still a manual payment.

## Screens

- OPD collect: `src/features/opd/billing/components/CollectPaymentModal.jsx`. Used from the billing list, bill view, and appointment list collect action.
- Patient registration bill preview: `src/features/opd/components/register/RegisterPatientBillModal.jsx`. Pay Online calls `payOnlineRegistration` in `src/features/opd/hooks/useRegisterPatientFlow.js`. That saves the visit with pay later (same patient and appointment creation as Confirm & Register), then `usePayment` opens Cashfree for the amount entered. A second click reuses the saved visit. Cash, Card, and UPI still use Confirm & Register and `POST /opd/visit/{id}/pay`.
- Book appointment: `src/features/opd/pages/BookAppointmentPage.jsx` `payOnlineBooking`. It books the appointment, generates the visit unpaid, then charges the full preview total. Pay & confirm booking is unchanged.
- Generate OPD bill: `src/features/opd/billing/pages/OpdBillPage.jsx` `payOnlineBill` and the Pay Online button in `OpdBillPaymentFooter.jsx`. The visit is saved unpaid, then Cashfree charges Amount Received. Generate & Save Bill still records cash, card, or UPI in the same request.
- IPD bill: `src/features/ipd/pages/IpdBillPreviewPage.jsx`, next to Collect payment.
- IPD discharge: `src/features/ipd/components/DischargeWizard.jsx`. After a verified online payment, confirm discharge does not collect that balance again.
- Subscription and registration invoices: `src/features/Platform Admin/shared/components/RecordPaymentDialog.jsx`. Pay Online charges the full invoice. Record payment is still the manual method.

## Webhooks, retries, and restarts

`POST /payments/webhooks/cashfree` is `cashfree_webhook` in `payment_gateway/routers/webhook_router.py`. It does not use a user JWT.

`handle_cashfree_webhook` in `payment_gateway/service/webhook_service.py`:

- Finds the local order by Cashfree `order_id`.
- `CashfreeProvider.verify_webhook` checks `x-webhook-timestamp` and `x-webhook-signature` against the raw body (HMAC-SHA256, base64).
- Stores `gateway_webhook_events`. A repeated event id is ignored.
- Refund events are stored and ignored.
- Payment events call `apply_provider_state`, the same function as the verify API.

If the browser closes, open the bill again and press Pay Online. The same open order is not duplicated: a new idempotency key hits the in-progress check and returns 409 until the open order is no longer `created` or `pending`. Verification of the existing order is `POST /payments/orders/{id}/verify`. Staff can also call `POST /payments/reconciliation/run`, which uses `reconcile_open_orders` in `payment_gateway/service/reconciliation_service.py`.

`_advance` will not move a `successful` order back to `failed` if a late failure event arrives.

## Tables

Migration `alembic/versions/p1a2y3m4e5n6_gateway_payment_tables.py`:

- `gateway_payment_orders`
- `gateway_payment_attempts`
- `gateway_refunds` (unused by the API)
- `gateway_webhook_events`

Hospital balances remain on `opd_visits`, `payment_transactions`, `ipd_bills`, `ipd_payment_transactions`, and `subscription_invoices`.

## Roles

OPD and IPD online pay: `admin`, `manager`, `receptionist`, `opd_billing`, `ipd`, `accountant`, `legal_finance`, `platform_admin`, and the user must belong to that hospital.

Subscription online pay: platform `accountant`, `legal_finance`, or `platform_admin`, or the hospital `admin` for that tenant.

Patients cannot call these order APIs.

## What is still manual

Cashfree must be able to reach the webhook URL. A laptop without a public URL will not receive webhooks. The verify button and reconciliation cover that case.

Live hospital merchant accounts and split settlement are not configured. Sandbox uses the shared test merchant in `.env`.
