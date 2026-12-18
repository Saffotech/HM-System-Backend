from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from payment_gateway.service import payment_service


def test_verify_rejects_amount_mismatch(monkeypatch):
    order = SimpleNamespace(
        id=1,
        provider_order_id="sc1",
        provider="cashfree",
        merchant_account="cashfree:test",
        currency="INR",
        amount=Decimal("100.00"),
        status="pending",
        completed_at=None,
        failure_reason=None,
    )

    class Provider:
        def fetch_order(self, _order_id):
            return SimpleNamespace(currency="INR", amount=Decimal("90.00"), merchant_account="cashfree:test", status="successful")

        def fetch_payments(self, _order_id):
            return []

    monkeypatch.setattr(payment_service, "get_provider_for_account", lambda *_args: Provider())

    class Query:
        def filter(self, *_args):
            return self

        def with_for_update(self):
            return self

        def one(self):
            return order

    class DB:
        def query(self, _model):
            return Query()

        def commit(self):
            return None

    with pytest.raises(HTTPException) as caught:
        payment_service.apply_provider_state(DB(), order)
    assert caught.value.status_code == 409
