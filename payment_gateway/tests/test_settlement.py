from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from payment_gateway.providers.cashfree_provider import CashfreeProvider
from payment_gateway.service import settlement_service


@pytest.fixture
def settlement_import(monkeypatch):
    payload = {
        "order_details": {"order_id": "sc42"},
        "payment_details": {
            "cf_payment_id": "1234",
            "payment_amount": "1000.00",
            "payment_currency": "INR",
            "charges_currency": "INR",
            "pg_service_charge": "19.50",
            "pg_service_tax": "3.51",
            "settlement_amount": "976.99",
        },
        "settlement_details": {
            "cf_settlement_id": "5678",
            "status": "SUCCESS",
            "settlement_currency": "INR",
            "settlement_utr": "BANK-001",
            "settlement_processed_on": "2026-11-15T09:15:22+05:30",
        },
    }
    provider = Mock(spec=CashfreeProvider)
    provider.fetch_order_settlement.return_value = payload
    monkeypatch.setattr(settlement_service, "get_provider_for_account", lambda *_: provider)
    order = SimpleNamespace(
        id=42, provider_order_id="sc42", status="successful", provider="cashfree",
        merchant_account="cashfree:test", currency="INR", environment="test", billing_module="ipd_bill",
    )
    attempt = SimpleNamespace(id=4, amount=Decimal("1000.00"), currency="INR")
    db = Mock()
    db.query.return_value.filter.return_value.with_for_update.return_value.one_or_none.return_value = order
    db.query.return_value.filter_by.return_value.one_or_none.return_value = attempt
    db.execute.return_value.scalar_one.return_value = 5
    item = SimpleNamespace(
        payment_amount=Decimal("1000.00"), gateway_fee=Decimal("19.50"),
        gateway_tax=Decimal("3.51"), net_settlement_amount=Decimal("976.99"),
    )
    settlement = SimpleNamespace(
        status="SUCCESS", currency="INR", provider_settlement_id="5678", utr="BANK-001", processed_at=None,
    )
    db.get.side_effect = [item, settlement]
    user = SimpleNamespace(tenant_id=1, role_obj=SimpleNamespace(name="accountant"))
    return db, user, payload


def test_import_preserves_provider_money_and_uses_idempotent_writes(settlement_import):
    db, user, _ = settlement_import
    result = settlement_service.sync_order_settlement(db, user, 42)
    assert result["gateway_fee"] == "19.50"
    assert result["gateway_tax"] == "3.51"
    assert result["total_deductions"] == "23.01"
    assert result["net_settlement_amount"] == "976.99"
    assert result["settlement_utr"] == "BANK-001"
    statements = [call.args[0] for call in db.execute.call_args_list]
    assert all("ON CONFLICT" in str(statement) for statement in statements)
    assert statements[1].compile().params["net_settlement_amount"] == Decimal("976.99")
    db.commit.assert_called_once()


@pytest.mark.parametrize(("field", "value", "expected_status"), [
    ("payment_amount", "100.00", 409),
    ("charges_currency", "USD", 409),
    ("pg_service_tax", None, 502),
])
def test_rejects_mismatched_or_incomplete_cashfree_data(settlement_import, field, value, expected_status):
    db, user, payload = settlement_import
    payload["payment_details"][field] = value
    with pytest.raises(HTTPException) as raised:
        settlement_service.sync_order_settlement(db, user, 42)
    assert raised.value.status_code == expected_status
    db.execute.assert_not_called()


def test_non_finance_role_cannot_read_settlements():
    user = SimpleNamespace(tenant_id=1, role_obj=SimpleNamespace(name="patient"))
    with pytest.raises(HTTPException) as raised:
        settlement_service.settlement_report(Mock(), user, "test", 1, 20)
    assert raised.value.status_code == 403


def test_order_settlement_fetch_uses_its_documented_api_version(monkeypatch):
    provider = CashfreeProvider(
        app_id="app", secret_key="secret", base_url="https://sandbox.cashfree.com/pg",
        api_version="2025-01-01", environment="test", timeout_seconds=5,
        webhook_tolerance_seconds=300,
    )
    request = Mock(return_value={"order_details": {"order_id": "sc42"}})
    monkeypatch.setattr(provider, "_request", request)
    assert provider.fetch_order_settlement("sc42") == request.return_value
    request.assert_called_once_with("GET", "/orders/sc42/settlements", api_version="2026-01-01")
