from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from config import CashfreeMerchant, settings
from payment_gateway.providers.provider_factory import (
    UnsupportedPaymentProvider, get_provider, get_provider_for_account,
)
from payment_gateway.service import bank_reconciliation as bank


def test_hospital_order_keeps_its_original_merchant_when_route_changes(monkeypatch):
    def merchant(app_id):
        return CashfreeMerchant(app_id=app_id, secret_key="test-secret", environment="test")

    monkeypatch.setattr(settings, "PAYMENT_MODE", "test")
    monkeypatch.setattr(settings, "CASHFREE_HOSPITAL_ROUTES", {1: "hospital-one", 2: "hospital-two"})
    monkeypatch.setattr(settings, "CASHFREE_MERCHANT_ACCOUNTS", {
        "hospital-one": merchant("test-one"), "hospital-two": merchant("test-two"),
    })
    first = get_provider("cashfree", tenant_id=1, scope="hospital")
    assert first.merchant_account == "cashfree:test:hospital-one"
    monkeypatch.setattr(settings, "CASHFREE_HOSPITAL_ROUTES", {1: "hospital-two"})
    assert get_provider("cashfree", tenant_id=1, scope="hospital").merchant_account == "cashfree:test:hospital-two"
    assert get_provider_for_account("cashfree", first.merchant_account).merchant_account == first.merchant_account


def test_missing_live_hospital_route_fails_closed(monkeypatch):
    monkeypatch.setattr(settings, "PAYMENT_MODE", "live")
    monkeypatch.setattr(settings, "CASHFREE_HOSPITAL_ROUTES", {})
    with pytest.raises(UnsupportedPaymentProvider):
        get_provider("cashfree", tenant_id=1, scope="hospital")


@pytest.fixture
def bank_credit(monkeypatch):
    db = Mock()
    db.get.return_value = None
    db.query.return_value.filter.return_value.first.return_value = None
    order = SimpleNamespace(
        provider="cashfree", merchant_account="cashfree:test:hospital-one", id=7,
        provider_order_id="sc7", tenant_id=1, settlement_scope="hospital", currency="INR",
    )
    batch = SimpleNamespace(
        id=5, status="SUCCESS", provider_settlement_id="batch", utr="UTR-1",
        currency="INR", processed_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    monkeypatch.setattr(bank, "_order", lambda *_, **__: order)
    monkeypatch.setattr(bank, "_linked_batch", lambda *_, **__: batch)
    provider = Mock()
    monkeypatch.setattr(bank, "get_provider_for_account", lambda *_: provider)
    provider.fetch_settlement_batch.return_value = {
        "data": [{"cf_settlement_id": "batch", "status": "SUCCESS", "settlement_utr": "UTR-1",
                  "amount_settled": "900.00", "adjustment": "-100.00"}],
        "cursor": None,
    }
    return db, order, provider


def test_match_uses_cashfree_batch_total_and_records_statement_credit(bank_credit):
    db, _, _ = bank_credit
    user = SimpleNamespace(id=8)
    credit = bank.StatementCredit(utr="UTR-1", amount="900", currency="INR", credited_on=date(2026, 1, 2))
    assert bank.match_statement_credit(db, user, 7, credit)["batch_adjustment"] == "-100.00"
    assert db.add.call_args.args[0].matched_by == 8
    db.commit.assert_called_once()


def test_wrong_credit_amount_does_not_record_a_match(bank_credit):
    db, _, _ = bank_credit
    credit = bank.StatementCredit(utr="UTR-1", amount="1000", currency="INR", credited_on=date(2026, 1, 2))
    with pytest.raises(HTTPException) as raised:
        bank.match_statement_credit(db, SimpleNamespace(id=8), 7, credit)
    assert raised.value.status_code == 409
    db.add.assert_not_called()


def test_shared_hospital_account_cannot_match_merchant_wide_credit(bank_credit):
    db, order, provider = bank_credit
    order.merchant_account = "cashfree:test"
    credit = bank.StatementCredit(utr="UTR-1", amount="900", currency="INR", credited_on=date(2026, 1, 2))
    with pytest.raises(HTTPException) as raised:
        bank.match_statement_credit(db, SimpleNamespace(id=8), 7, credit)
    assert raised.value.status_code == 409
    provider.fetch_settlement_batch.assert_not_called()


def test_adjustments_include_only_requested_order_and_batch(bank_credit):
    db, _, provider = bank_credit
    details = {
        "event_id": "REF-1", "event_type": "REFUND", "event_status": "SUCCESS",
        "sale_type": "DEBIT", "event_currency": "INR", "event_settlement_amount": "100.00",
    }
    provider.fetch_settlement_events.return_value = {
        "data": [
            {"order_details": {"order_id": order}, "settlement_details": {"cf_settlement_id": batch},
             "event_details": details}
            for order, batch in [("sc7", "later-batch"), ("sc8", "later-batch"), ("sc7", "another-batch")]
        ],
        "cursor": "next",
    }
    result = bank.order_adjustments(db, Mock(), 7, bank.AdjustmentQuery(settlement_id="later-batch"))
    assert result["items"] == [details]
    assert result["cursor"] == "next"
