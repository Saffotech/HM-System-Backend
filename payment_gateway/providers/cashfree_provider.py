"""Cashfree Payment Gateway API version 2025-01-01.

Endpoints and signature rules follow https://www.cashfree.com/docs/api-reference/payments/latest/orders/create
and https://www.cashfree.com/docs/payments/online/webhooks/signature-verification
"""
import base64
import hashlib
import hmac
import logging
import time
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Optional
from urllib.parse import quote

import httpx

from payment_gateway.providers.base_provider import (
    CreateOrderRequest,
    NormalizedWebhook,
    PaymentProvider,
    ProviderOrder,
    ProviderPayment,
    ProviderRefund,
    RefundRequest,
)

logger = logging.getLogger("payment_gateway.cashfree")


class CashfreeResourceNotFound(RuntimeError):
    pass


_MONEY = Decimal("0.01")
SANDBOX_BASE = "https://sandbox.cashfree.com/pg"
PRODUCTION_BASE = "https://api.cashfree.com/pg"

_ORDER_STATUS = {
    "ACTIVE": "pending",
    "PAID": "successful",
    "EXPIRED": "expired",
    "TERMINATED": "cancelled",
    "TERMINATION_REQUESTED": "pending",
}
_PAYMENT_STATUS = {
    "SUCCESS": "successful",
    "FAILED": "failed",
    "PENDING": "pending",
    "NOT_ATTEMPTED": "pending",
    "USER_DROPPED": "cancelled",
    "CANCELLED": "cancelled",
    "VOID": "cancelled",
    "FLAGGED": "pending",
}
_REFUND_STATUS = {
    "SUCCESS": "successful",
    "PENDING": "pending",
    "CANCELLED": "cancelled",
    "ONHOLD": "pending",
    "FAILED": "failed",
}


def _money(value: Any) -> Decimal:
    return Decimal(str(value)).quantize(_MONEY, rounding=ROUND_HALF_UP)


def _map(table: dict[str, str], raw: Optional[str], default: str = "pending") -> str:
    if not raw:
        return default
    return table.get(str(raw).upper(), default)


class CashfreeProvider(PaymentProvider):
    name = "cashfree"

    def __init__(
        self,
        app_id: str,
        secret_key: str,
        base_url: str,
        api_version: str,
        environment: str,
        timeout_seconds: float,
        webhook_tolerance_seconds: int,
    ) -> None:
        if not app_id or not secret_key:
            raise RuntimeError("Cashfree merchant credentials are not configured")
        base = base_url.rstrip("/")
        if environment == "test" and base != SANDBOX_BASE:
            raise RuntimeError("Test mode only allows the Cashfree sandbox base URL")
        if environment == "live" and base != PRODUCTION_BASE:
            raise RuntimeError("Live mode requires the Cashfree production base URL")
        self._app_id = app_id
        self._secret_key = secret_key
        self._base_url = base
        self._api_version = api_version
        self.environment = environment
        self.merchant_account = f"cashfree:{environment}"
        self._timeout = timeout_seconds
        self._tolerance = webhook_tolerance_seconds

    def _headers(self, idempotency_key: Optional[str] = None) -> dict[str, str]:
        headers = {
            "x-client-id": self._app_id,
            "x-client-secret": self._secret_key,
            "x-api-version": self._api_version,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if idempotency_key:
            headers["x-idempotency-key"] = idempotency_key
        return headers

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: Optional[dict] = None,
        idempotency_key: Optional[str] = None,
        api_version: Optional[str] = None,
    ) -> dict[str, Any]:
        url = f"{self._base_url}{path}"
        headers = self._headers(idempotency_key)
        if api_version:
            headers["x-api-version"] = api_version
        try:
            response = httpx.request(
                method,
                url,
                headers=headers,
                json=json_body,
                timeout=self._timeout,
            )
        except httpx.TimeoutException as exc:
            logger.warning("Cashfree timeout method=%s path=%s", method, path)
            raise RuntimeError("Payment provider timed out") from exc
        except httpx.RequestError as exc:
            logger.warning("Cashfree connection error method=%s path=%s", method, path)
            raise RuntimeError("Payment provider is unreachable") from exc
        if response.status_code >= 500:
            logger.warning("Cashfree server error status=%s path=%s", response.status_code, path)
            raise RuntimeError("Payment provider returned an error")
        if response.status_code >= 400:
            message = "Payment provider rejected the request"
            try:
                body = response.json()
                message = body.get("message") or body.get("error") or message
            except Exception:
                pass
            if response.status_code == 404:
                raise CashfreeResourceNotFound(message)
            raise RuntimeError(message)
        if not response.content:
            return {}
        return response.json()

    def _order(self, data: dict[str, Any], session_id: Optional[str] = None) -> ProviderOrder:
        return ProviderOrder(
            provider=self.name,
            merchant_account=self.merchant_account,
            environment=self.environment,
            provider_order_id=str(data["order_id"]),
            amount=_money(data["order_amount"]),
            currency=str(data.get("order_currency") or "INR"),
            status=_map(_ORDER_STATUS, data.get("order_status")),
            payment_session_id=session_id or data.get("payment_session_id"),
            raw_status=data.get("order_status"),
        )

    def _payment(self, data: dict[str, Any]) -> ProviderPayment:
        payment_id = data.get("cf_payment_id") or data.get("payment_id")
        return ProviderPayment(
            provider_payment_id=str(payment_id),
            provider_order_id=str(data.get("order_id") or ""),
            amount=_money(data.get("payment_amount") or data.get("order_amount") or 0),
            currency=str(data.get("payment_currency") or data.get("order_currency") or "INR"),
            status=_map(_PAYMENT_STATUS, data.get("payment_status")),
            method=(data.get("payment_group") or data.get("payment_method") or None),
            raw_status=data.get("payment_status"),
        )

    def create_order(self, request: CreateOrderRequest) -> ProviderOrder:
        body: dict[str, Any] = {
            "order_id": request.merchant_order_id,
            "order_amount": float(request.amount),
            "order_currency": request.currency,
            "customer_details": {
                "customer_id": request.customer.customer_id,
                "customer_name": request.customer.customer_name,
                "customer_email": request.customer.customer_email,
                "customer_phone": request.customer.customer_phone,
            },
        }
        if request.return_url:
            body["order_meta"] = {"return_url": request.return_url}
        data = self._request(
            "POST",
            "/orders",
            json_body=body,
            idempotency_key=request.idempotency_key,
        )
        return self._order(data)

    def fetch_order_settlement(self, provider_order_id: str) -> dict[str, Any]:
        return self._request(
            "GET", f"/orders/{quote(provider_order_id, safe='')}/settlements",
            api_version="2026-01-01",
        )

    def fetch_settlement_batch(self, settlement_id: str) -> dict[str, Any]:
        return self._request(
            "POST", "/settlements", api_version="2026-01-01",
            json_body={"filters": {"cf_settlement_ids": [settlement_id]}, "pagination": {"limit": 10}},
        )

    def fetch_settlement_events(self, settlement_id: str, cursor: str | None) -> dict[str, Any]:
        pagination = {"limit": 100}
        if cursor:
            pagination["cursor"] = cursor
        return self._request(
            "POST", "/settlement/recon", api_version="2026-01-01",
            json_body={"filters": {"cf_settlement_ids": [settlement_id]}, "pagination": pagination},
        )

    def fetch_order(self, provider_order_id: str) -> ProviderOrder:
        data = self._request("GET", f"/orders/{provider_order_id}")
        return self._order(data)

    def fetch_payments(self, provider_order_id: str) -> list[ProviderPayment]:
        data = self._request("GET", f"/orders/{provider_order_id}/payments")
        rows = data if isinstance(data, list) else data.get("payments") or []
        return [self._payment(row) for row in rows]

    def fetch_payment(self, provider_order_id: str, provider_payment_id: str) -> ProviderPayment:
        data = self._request(
            "GET",
            f"/orders/{provider_order_id}/payments/{provider_payment_id}",
        )
        return self._payment(data)

    def initiate_refund(self, request: RefundRequest) -> ProviderRefund:
        data = self._request(
            "POST",
            f"/orders/{request.provider_order_id}/refunds",
            json_body={
                "refund_amount": float(request.amount),
                "refund_id": request.merchant_refund_id,
                "refund_note": request.note or "Refund",
            },
            idempotency_key=request.merchant_refund_id,
        )
        return ProviderRefund(
            provider_refund_id=str(data.get("refund_id") or request.merchant_refund_id),
            provider_order_id=str(data.get("order_id") or request.provider_order_id),
            amount=_money(data.get("refund_amount") or request.amount),
            currency=str(data.get("refund_currency") or "INR"),
            status=_map(_REFUND_STATUS, data.get("refund_status")),
            raw_status=data.get("refund_status"),
        )

    def fetch_refund(self, provider_order_id: str, provider_refund_id: str) -> ProviderRefund:
        data = self._request(
            "GET",
            f"/orders/{provider_order_id}/refunds/{provider_refund_id}",
        )
        return ProviderRefund(
            provider_refund_id=str(data.get("refund_id") or provider_refund_id),
            provider_order_id=str(data.get("order_id") or provider_order_id),
            amount=_money(data.get("refund_amount") or 0),
            currency=str(data.get("refund_currency") or "INR"),
            status=_map(_REFUND_STATUS, data.get("refund_status")),
            raw_status=data.get("refund_status"),
        )

    def verify_webhook(self, raw_body: bytes, headers: dict[str, str]) -> None:
        lowered = {key.lower(): value for key, value in headers.items()}
        signature = lowered.get("x-webhook-signature")
        timestamp = lowered.get("x-webhook-timestamp")
        if not signature or not timestamp:
            raise PermissionError("Missing Cashfree webhook signature")
        try:
            ts = int(timestamp)
        except ValueError as exc:
            raise PermissionError("Invalid Cashfree webhook timestamp") from exc
        # Cashfree sends Unix milliseconds. Preserve the original header for HMAC.
        if ts >= 10**12:
            ts //= 1000
        if abs(int(time.time()) - ts) > self._tolerance:
            raise PermissionError("Cashfree webhook timestamp is outside the allowed window")
        signed = timestamp.encode("utf-8") + raw_body
        digest = hmac.new(self._secret_key.encode("utf-8"), signed, hashlib.sha256).digest()
        expected = base64.b64encode(digest).decode("utf-8")
        if not hmac.compare_digest(expected, signature):
            raise PermissionError("Invalid Cashfree webhook signature")

    def normalize_webhook(self, payload: dict[str, Any]) -> NormalizedWebhook:
        data = payload.get("data") or {}
        order = data.get("order") or {}
        payment = data.get("payment") or {}
        refund = data.get("refund") or {}
        event_type = str(payload.get("type") or payload.get("event") or "unknown")
        raw_status = (
            payment.get("payment_status")
            or refund.get("refund_status")
            or order.get("order_status")
        )
        if refund:
            status = _map(_REFUND_STATUS, raw_status)
        elif payment:
            status = _map(_PAYMENT_STATUS, raw_status)
        else:
            status = _map(_ORDER_STATUS, raw_status)
        amount = None
        for candidate in (
            payment.get("payment_amount"),
            refund.get("refund_amount"),
            order.get("order_amount"),
        ):
            if candidate is not None:
                amount = _money(candidate)
                break
        currency = (
            payment.get("payment_currency")
            or refund.get("refund_currency")
            or order.get("order_currency")
        )
        event_id = str(
            payload.get("event_id")
            or payload.get("webhook_id")
            or f"{event_type}:{order.get('order_id')}:{payment.get('cf_payment_id')}:{refund.get('refund_id')}"
        )
        return NormalizedWebhook(
            event_id=event_id,
            event_type=event_type,
            provider_order_id=order.get("order_id"),
            provider_payment_id=(
                str(payment["cf_payment_id"]) if payment.get("cf_payment_id") else None
            ),
            provider_refund_id=refund.get("refund_id"),
            amount=amount,
            currency=currency,
            status=status,
            payload=payload,
        )
