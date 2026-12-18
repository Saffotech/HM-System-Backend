import base64
import hmac
import time

import pytest

from payment_gateway.providers.cashfree_provider import CashfreeProvider


def test_logs_do_not_require_secret_in_error():
    provider = CashfreeProvider(
        app_id="app",
        secret_key="super-secret-value",
        base_url="https://sandbox.cashfree.com/pg",
        api_version="2025-01-01",
        environment="test",
        timeout_seconds=5,
        webhook_tolerance_seconds=300,
    )
    assert "super-secret-value" not in repr(provider.merchant_account)
    assert provider._headers()["x-client-secret"] == "super-secret-value"


@pytest.mark.parametrize("units", [1, 1000])
def test_webhook_timestamp_supports_seconds_and_cashfree_milliseconds(units):
    provider = CashfreeProvider(
        app_id="app",
        secret_key="secret",
        base_url="https://sandbox.cashfree.com/pg",
        api_version="2025-01-01",
        environment="test",
        timeout_seconds=5,
        webhook_tolerance_seconds=300,
    )
    body = b"{}"
    now = int(time.time())
    timestamp = str(now * units)
    signature = base64.b64encode(hmac.digest(b"secret", timestamp.encode() + body, "sha256")).decode()
    provider.verify_webhook(body, {"x-webhook-timestamp": timestamp, "x-webhook-signature": signature})
    stale = str((now - 3600) * units)
    stale_signature = base64.b64encode(hmac.digest(b"secret", stale.encode() + body, "sha256")).decode()
    with pytest.raises(PermissionError, match="outside the allowed window"):
        provider.verify_webhook(body, {"x-webhook-timestamp": stale, "x-webhook-signature": stale_signature})
