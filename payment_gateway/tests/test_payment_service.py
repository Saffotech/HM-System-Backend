from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from Models.ipd import IpdAdmission, IpdBill
from Services import ipd_service
from payment_gateway.schema.payment_schema import CreatePaymentOrderRequest
from payment_gateway.service import payment_service
from payment_gateway.service.payment_service import _advance, _money


def test_money_is_decimal_cents():
    assert str(_money(10.1 + 0.2)) == "10.30"


def test_success_is_not_replaced_by_a_later_failure():
    order = SimpleNamespace(status="successful", updated_at=None)
    _advance(order, "failed")
    assert order.status == "successful"


def test_pending_can_become_successful():
    order = SimpleNamespace(status="pending", updated_at=None)
    _advance(order, "successful")
    assert order.status == "successful"


@pytest.mark.parametrize("amount", [Decimal("750.00"), Decimal("750.01")])
def test_online_ipd_order_uses_refreshed_balance(monkeypatch, amount):
    bill = SimpleNamespace(
        status="finalized", tenant_id=1, admission_id=2, balance_due=225
    )
    admission = SimpleNamespace(patient_id=3)
    bill_query = Mock()
    bill_query.filter.return_value.first.return_value = bill
    admission_query = Mock()
    admission_query.filter.return_value.first.return_value = admission
    order_query = Mock()
    order_query.filter.return_value.first.return_value = None
    order_model = Mock(side_effect=SimpleNamespace)
    monkeypatch.setattr(payment_service, "GatewayPaymentOrder", order_model)
    db = Mock()
    db.query.side_effect = {
        IpdBill: bill_query,
        IpdAdmission: admission_query,
        order_model: order_query,
    }.__getitem__
    user = SimpleNamespace(id=4, tenant_id=1, role_obj=SimpleNamespace(name="ipd"))
    request = CreatePaymentOrderRequest(
        billing_module="ipd_bill", reference_id=5, amount=amount, idempotency_key="ipd-test-order"
    )

    def refresh_balance(session, open_bill):
        assert session is db
        assert open_bill is bill
        bill_query.filter.return_value.with_for_update.assert_called_once_with()
        open_bill.balance_due = 750

    monkeypatch.setattr(ipd_service, "sync_open_bill_to_live_charges", refresh_balance)
    monkeypatch.setattr(payment_service, "_require_enabled", lambda: None)
    provider = SimpleNamespace(name="cashfree", merchant_account="test", environment="test")
    monkeypatch.setattr(payment_service, "get_provider", lambda **_: provider)
    submit = Mock(side_effect=lambda session, order, provider: order)
    monkeypatch.setattr(payment_service, "_submit", submit)

    if amount == Decimal("750.00"):
        order = payment_service.create_order(db, user, request)
        assert order.amount == amount
        submit.assert_called_once_with(db, order, provider)
    else:
        with pytest.raises(HTTPException, match="Amount is outside the outstanding balance"):
            payment_service.create_order(db, user, request)
        submit.assert_not_called()
