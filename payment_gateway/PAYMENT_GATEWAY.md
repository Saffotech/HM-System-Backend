# SaffoCare payment gateway

This guide matches the code in this workspace. Read it in the order at the bottom.

## Architecture

Hospital balances stay on the existing tables:

- OPD: `opd_visits` plus `payment_transactions` (`Models/opd_billing.py`, `Services/opd_helpers.py` `record_payment`)
- IPD: `ipd_bills` plus `ipd_payment_transactions` (`Services/ipd_service.py` `collect_payment` is the manual path)
- Subscriptions: `subscription_invoices` (`Services/invoice_service.py` `record_payment` is the manual path)

The gateway only stores the online attempt. After Cashfree confirms a payment, the service writes one of those existing ledger rows. Cash, manual UPI, card, cheque, insurance, and bank transfer are unchanged.

`payment_gateway/providers/base_provider.py` is the contract. `cashfree_provider.py` is the only implementation. `provider_factory.py` refuses Razorpay. New orders use `PAYMENT_PROVIDER`. An existing order always uses the `provider` and `merchant_account` saved on that row.

## Environment

Read by `config.py` `Settings`. Values already live in `HM-System-Backend/.env`. Do not print them.

| Variable | Role |
| --- | --- |
| `PAYMENT_ENABLED` | Must be true or order creation returns 503 |
| `PAYMENT_PROVIDER` | `cashfree` only |
| `PAYMENT_MODE` | `test` is allowed. `live` is rejected |
| `PAYMENT_CURRENCY` | `INR` |
| `CASHFREE_APP_ID` | Sent as `x-client-id`. Never sent to the browser |
| `CASHFREE_SECRET_KEY` | Sent as `x-client-secret` and used for webhook HMAC |
| `CASHFREE_BASE_URL` | Sandbox must be `https://sandbox.cashfree.com/pg` |
| `CASHFREE_API_VERSION` | `2025-01-01` |
| `CASHFREE_WEBHOOK_TOLERANCE_SECONDS` | Rejects old webhook timestamps |
| `PAYMENT_HTTP_TIMEOUT_SECONDS` | HTTPX timeout |

Test mode always sends the dummy customer in `payment_service.py` `_DUMMY_CUSTOMER`.

No new Python package was added. The provider uses `httpx`, which the smoke test already used. The browser loads Cashfree's script from `https://sdk.cashfree.com/js/v3/cashfree.js`.

## Files

| File | Purpose |
| --- | --- |
| `providers/base_provider.py` | Dataclasses and the abstract provider methods |
| `providers/cashfree_provider.py` | Cashfree HTTP calls, status maps, webhook signature |
| `providers/provider_factory.py` | Builds Cashfree for the current mode or for a stored merchant account |
| `models/payment_order.py` | `gateway_payment_orders` |
| `models/payment_transaction.py` | `gateway_payment_attempts`, one row per Cashfree payment id |
| `models/payment_refund.py` | `gateway_refunds` |
| `models/webhook_event.py` | `gateway_webhook_events`, unique per provider event id |
| `schema/payment_schema.py` | Create-order and transaction response models |
| `schema/refund_schema.py` | Refund request and response |
| `service/payment_service.py` | Quote, create, verify, ledger posting |
| `service/payment_verification_service.py` | Thin wrapper around verify |
| `service/webhook_service.py` | Signature check, then verify |
| `service/refund_service.py` | Role-checked refunds. Does not reverse the hospital ledger |
| `service/reconciliation_service.py` | Re-reads open orders from Cashfree |
| `routers/payment_router.py` | Authenticated `/payments` routes |
| `routers/webhook_router.py` | `POST /payments/webhooks/cashfree`, no JWT |
| `tests/cashfree_smoke_test.py` | Real sandbox order create. Not a paid checkout |
| `alembic/versions/p1a2y3m4e5n6_gateway_payment_tables.py` | Creates the four tables |

Frontend:

| File | Purpose |
| --- | --- |
| `src/payments/services/paymentApi.js` | Hospital session client |
| `src/payments/providers/CashfreeCheckout.jsx` | Loads the SDK and opens the modal |
| `src/payments/hooks/usePayment.js` | Create, checkout, then verify even if checkout throws |
| `src/payments/components/PaymentCheckout.jsx` | Pay Online button |
| `src/features/opd/billing/components/CollectPaymentModal.jsx` | OPD button beside Collect & Update |
| `src/features/opd/components/register/RegisterPatientBillModal.jsx` | Pay Online on `/patients/register`. `useRegisterPatientFlow.payOnlineRegistration` creates the visit unpaid, then checks out |
| `src/features/opd/pages/BookAppointmentPage.jsx` | Pay Online books the appointment, saves the visit unpaid, then checks out the full total |
| `src/features/opd/billing/components/OpdBillPaymentFooter.jsx` | Pay Online on generate-bill. `OpdBillPage.payOnlineBill` saves the visit unpaid, then checks out Amount Received |
| `src/features/ipd/pages/IpdBillPreviewPage.jsx` | IPD bill button |
| `src/features/ipd/components/DischargeWizard.jsx` | Discharge settlement button |
| `src/features/Platform Admin/shared/components/RecordPaymentDialog.jsx` | Subscription button using `platformApi` |

## Request flow

1. The button calls `usePayment.payOnline`.
2. Hospital screens use `paymentApi.js` `createPaymentOrder`. Platform invoices pass `createSubscriptionPaymentOrder` from `invoiceApi.js`, because the platform client must not use the hospital session.
3. `POST /payments/orders` runs `payment_service.create_order`.
4. `quote_bill` loads the OPD visit, IPD bill, or subscription invoice and checks the user. Billing roles are admin, manager, receptionist, opd_billing, ipd, accountant, legal_finance, and platform_admin, and the user's `tenant_id` must match. A patient can pay only when `patients.user_id` is their user id. There is no patient-portal Pay Online screen in the frontend.
5. The amount is the outstanding balance, or a smaller partial amount for OPD and IPD. Subscription orders must be the full remaining amount, same rule as `invoice_service.record_payment`.
6. If this user already has an open order for the same bill and amount, that order is returned so a closed checkout can be tried again. A different amount while one is open returns 409.
7. The row is flushed first. Cashfree `order_id` is `sc{id}`. `CashfreeProvider.create_order` POSTs `/orders` with `x-client-id`, `x-client-secret`, `x-api-version`, and `x-idempotency-key`.
8. The response `payment_session_id` is saved. The secret is not.
9. `openCashfreeCheckout` calls `cashfree.checkout` with that session id and `mode: sandbox`.
10. The hook then calls `POST /payments/orders/{id}/verify` even when the modal reports an error.
11. `apply_provider_state` locks the order, GETs `/orders/{id}` and `/orders/{id}/payments`, and checks amount, currency, and merchant account.
12. Each `SUCCESS` payment inserts `gateway_payment_attempts`. The unique key `(provider, provider_payment_id)` blocks a second ledger row.
13. OPD calls `record_payment`, then `link_orphan_visit_to_appointment`, `enqueue_after_payment_with_notifications`, and `notify_opd_payment_pending` when the visit is still partial. IPD updates `ipd_bills` the same way `ipd_service.collect_payment` does. Subscription sets status `Paid`, method `UPI` or `Card`, queues `queue_payment_emails`, and writes `invoice.pay` audit.
14. The database commit happens, then `dispatch_admin_emails` sends queued mail.
15. A later failed or cancelled webhook cannot move a successful order backward. That rule is `_advance`.

## Webhooks

`webhook_router.cashfree_webhook` reads the raw body. `CashfreeProvider.verify_webhook` requires `x-webhook-timestamp` and `x-webhook-signature`. The signature is Base64 HMAC-SHA256 of `timestamp + raw body` using the secret. The timestamp must be inside the tolerance window. The handler then confirms the order again with the GET APIs instead of trusting the webhook JSON as the ledger source. Duplicate `event_id` values return `duplicate: true`.

## Status map

Cashfree order: `ACTIVE` pending, `PAID` successful, `EXPIRED` expired, `TERMINATED` cancelled.

Cashfree payment: `SUCCESS` successful, `FAILED` failed, `USER_DROPPED` and `CANCELLED` cancelled, `PENDING` and `NOT_ATTEMPTED` pending.

## How to test

Unit tests, no network:

```powershell
d:\Saffocare-paymentGateway\.venv\Scripts\python.exe -m pytest payment_gateway/tests -q --ignore=payment_gateway/tests/cashfree_smoke_test.py
```

Sandbox connectivity only. This creates an order that is not linked to a bill and does not take payment:

```powershell
d:\Saffocare-paymentGateway\.venv\Scripts\python.exe -m payment_gateway.tests.cashfree_smoke_test
```

Manual bill payment:

1. Start the API and the Vite app against this workspace database.
2. Open an unpaid OPD bill, IPD bill, or discharge balance, or a pending platform subscription invoice.
3. Click Pay Online. Use Cashfree sandbox test card data from Cashfree's docs. Do not type a real card or real patient details.
4. After the modal closes, the UI must show the status returned by verify.
5. On success, the existing bill balance drops and a payment row exists with reference `cashfree:{cf_payment_id}`.
6. Close the modal without paying, then click Pay Online again for the same amount. It should reuse the open order, not create a second one.
7. Collect & Update, IPD Collect payment, and Record payment must still save cash or manual references.

## Adding another provider later

Implement `PaymentProvider`, register it in `get_provider` and `get_provider_for_account`, and add a checkout branch in `CashfreeCheckout.jsx` or a sibling file. Do not change `quote_bill` or `_post_ledger` for a new provider. Historical rows must keep using their stored `merchant_account`.

## Where money is collected

Pay Online is on every mounted screen that collects hospital or subscription money and already has a server bill id.

| Screen | File | Manual API | Online |
| --- | --- | --- | --- |
| OPD new bill | `src/features/opd/billing/pages/OpdBillPage.jsx` and `OpdBillPaymentFooter.jsx` | `POST /opd/bill/generate` | Pay Online after the visit exists |
| OPD registration bill | `src/features/opd/components/register/RegisterPatientBillModal.jsx` | patient register | Pay Online |
| Book appointment | `src/features/opd/pages/BookAppointmentPage.jsx` | appointment create | Pay Online |
| Collect payment dialog | `src/features/opd/billing/components/CollectPaymentModal.jsx` | `POST /opd/visit/{id}/payment` | `opd_visit` |
| Billing list and view bill | `BillingListPage.jsx`, `ViewBillPage.jsx`, `AppointmentListPage.jsx` | open the collect dialog | same dialog |
| IPD bill | `src/features/ipd/pages/IpdBillPreviewPage.jsx` | `POST /ipd/bills/{id}/payment` | `ipd_bill` |
| IPD discharge | `src/features/ipd/components/DischargeWizard.jsx` | same IPD collect | `ipd_bill` |
| Platform invoice | `src/features/Platform Admin/shared/components/RecordPaymentDialog.jsx` | `POST /platform/invoices/{id}/payments` | `subscription_invoice` through `platformApi` |

Not a gateway payment:

- Pharmacy dispense records a price. It does not collect money.
- Lab screens do not collect money.
- `AdmitPatientForm.jsx` chooses self or insurance. It does not take a payment.
- `AddInsurancePaymentModal.jsx` is an insurer receipt. It is not imported by a page.
- `AddPatientPaymentModal.jsx` is not imported by a page.
- Legal `payment-confirmation` only advances a registration case. It does not take money.
- Reports only display payment modes.

Insurance copay on `IpdInsuranceClaimBillingCard.jsx` does collect a patient amount, but it stores a JSON entry on the claim. The amount uses the unsaved claim fields and GST on that card. It is not the IPD bill balance. Pay Online was not added there, because the gateway would have to invent a second outstanding figure. Pay the hospital bill from the IPD bill or discharge screen.

The patient billing API `pay_visit` exists. The patient UI has no payment screen, so no button was added.

## Learning order

1. `config.py` payment fields
2. `providers/base_provider.py`
3. `providers/cashfree_provider.py`
4. `providers/provider_factory.py`
5. `models/payment_order.py` and the other three model files
6. `service/payment_service.py` from `quote_bill` through `_post_ledger`
7. `routers/payment_router.py` and `webhook_router.py`
8. `src/payments/hooks/usePayment.js` and `CashfreeCheckout.jsx`
9. One screen: `CollectPaymentModal.jsx`

## Not done, on purpose

- Live merchant accounts and split settlement are not configured.
- A gateway refund does not reduce `paid_amount`. Finance still adjusts the bill.
- Laboratory and pharmacy have no separate Pay Online button. They are covered when the charge is an OPD visit or IPD bill.
- The patient portal API can pay an OPD visit, but the patient UI does not have Pay Online.
- A full browser payment with a sandbox test card was not executed in automation. The smoke test only proves order creation.
## Settlement reconciliation

Apply the database migrations before starting the backend. With payments enabled, the settlement worker checks up to 20 eligible orders per pass, every five minutes. Each order is checked at most once every six hours. Set `PAYMENT_SETTLEMENT_AUTO_SYNC=false` to disable the worker while keeping manual sync.

Use **Settlements → Reconcile** to match a statement credit against Cashfree's batch total, UTR, and currency. Enter the full bank credit shown on the statement. To find refund or dispute activity, enter the settlement ID that contains that adjustment, which may be later than the payment's original settlement. The API returns only adjustments tied to the selected order.

For a dedicated hospital merchant, set `CASHFREE_HOSPITAL_ROUTES` to a JSON map from tenant ID to merchant alias, for example `{"42":"hospital-42-test"}`. Set `CASHFREE_MERCHANT_ACCOUNTS` through a secret store to a JSON object keyed by alias. Each entry contains `environment` (`test` or `live`), `app_id`, and `secret_key` for the hospital's own Cashfree account. Use a separate alias for each merchant and environment. Keep prior aliases and their credentials available for existing orders. A hospital using the legacy shared account can still view its payment-level settlement details. Bank matching requires an isolated merchant account because a bank credit covers the entire merchant batch.

The Cashfree account must already be onboarded with the intended settlement bank account. Live order creation remains disabled by the application's existing live-payment gate.

Configure Cashfree's dispute notifications for each merchant account to POST to `/payments/webhooks/cashfree`. Use Cashfree's 2025-01-01 dispute webhook format. Disputes appear under **Settlements → Payment disputes** with Cashfree's status and response deadline. Continue to accept or contest a dispute, or upload evidence, in the corresponding Cashfree Merchant Dashboard.
