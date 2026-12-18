import base64
import hashlib
import hmac
import time
from decimal import Decimal

import pytest

from payment_gateway.providers.cashfree_provider import CashfreeProvider
from payment_gateway.providers.provider_factory import UnsupportedPaymentProvider, get_provider


def _provider():
    return CashfreeProvider(
        app_id="app",
        secret_key="secret",
        base_url="https://sandbox.cashfree.com/pg",
        api_version="2025-01-01",
        environment="test",
        timeout_seconds=5,
        webhook_tolerance_seconds=300,
    )


def test_cashfree_maps_paid_order():
    provider = _provider()
    order = provider._order({"order_id": "sc1", "order_amount": "100.00", "order_currency": "INR", "order_status": "PAID"})
    assert order.status == "successful"
    assert order.amount == Decimal("100.00")


def test_webhook_signature_accepts_official_payload():
    provider = _provider()
    raw = b'{"type":"PAYMENT_SUCCESS_WEBHOOK"}'
    timestamp = str(int(time.time()))
    digest = hmac.new(b"secret", timestamp.encode() + raw, hashlib.sha256).digest()
    signature = base64.b64encode(digest).decode()
    provider.verify_webhook(raw, {"x-webhook-timestamp": timestamp, "x-webhook-signature": signature})


def test_webhook_rejects_bad_signature():
    provider = _provider()
    with pytest.raises(PermissionError):
        provider.verify_webhook(b"{}", {"x-webhook-timestamp": str(int(time.time())), "x-webhook-signature": "nope"})


def test_razorpay_is_not_implemented(monkeypatch):
    monkeypatch.setattr("payment_gateway.providers.provider_factory.settings.PAYMENT_PROVIDER", "razorpay")
    monkeypatch.setattr("payment_gateway.providers.provider_factory.settings.PAYMENT_MODE", "test")
    with pytest.raises(UnsupportedPaymentProvider):
        get_provider()


def test_live_sandbox_url_is_rejected():
    with pytest.raises(RuntimeError):
        CashfreeProvider(
            app_id="app",
            secret_key="secret",
            base_url="https://sandbox.cashfree.com/pg",
            api_version="2025-01-01",
            environment="live",
            timeout_seconds=5,
            webhook_tolerance_seconds=300,
        )
