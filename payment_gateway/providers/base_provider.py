"""Provider-independent payment contract. No gateway-specific logic lives here."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Optional


@dataclass(frozen=True)
class CustomerInfo:
    customer_id: str
    customer_name: str
    customer_email: str
    customer_phone: str


@dataclass(frozen=True)
class CreateOrderRequest:
    merchant_order_id: str
    amount: Decimal
    currency: str
    customer: CustomerInfo
    idempotency_key: str
    return_url: Optional[str] = None


@dataclass(frozen=True)
class ProviderOrder:
    provider: str
    merchant_account: str
    environment: str
    provider_order_id: str
    amount: Decimal
    currency: str
    status: str
    payment_session_id: Optional[str] = None
    raw_status: Optional[str] = None


@dataclass(frozen=True)
class ProviderPayment:
    provider_payment_id: str
    provider_order_id: str
    amount: Decimal
    currency: str
    status: str
    method: Optional[str] = None
    raw_status: Optional[str] = None


@dataclass(frozen=True)
class RefundRequest:
    provider_order_id: str
    merchant_refund_id: str
    amount: Decimal
    note: Optional[str] = None


@dataclass(frozen=True)
class ProviderRefund:
    provider_refund_id: str
    provider_order_id: str
    amount: Decimal
    currency: str
    status: str
    raw_status: Optional[str] = None


@dataclass(frozen=True)
class NormalizedWebhook:
    event_id: str
    event_type: str
    provider_order_id: Optional[str]
    provider_payment_id: Optional[str]
    provider_refund_id: Optional[str]
    amount: Optional[Decimal]
    currency: Optional[str]
    status: str
    payload: dict[str, Any] = field(default_factory=dict)


class PaymentProvider(ABC):
    name: str
    environment: str
    merchant_account: str

    @abstractmethod
    def create_order(self, request: CreateOrderRequest) -> ProviderOrder:
        raise NotImplementedError

    @abstractmethod
    def fetch_order(self, provider_order_id: str) -> ProviderOrder:
        raise NotImplementedError

    @abstractmethod
    def fetch_payments(self, provider_order_id: str) -> list[ProviderPayment]:
        raise NotImplementedError

    @abstractmethod
    def fetch_payment(self, provider_order_id: str, provider_payment_id: str) -> ProviderPayment:
        raise NotImplementedError

    @abstractmethod
    def initiate_refund(self, request: RefundRequest) -> ProviderRefund:
        raise NotImplementedError

    @abstractmethod
    def fetch_refund(self, provider_order_id: str, provider_refund_id: str) -> ProviderRefund:
        raise NotImplementedError

    @abstractmethod
    def verify_webhook(self, raw_body: bytes, headers: dict[str, str]) -> None:
        raise NotImplementedError

    @abstractmethod
    def normalize_webhook(self, payload: dict[str, Any]) -> NormalizedWebhook:
        raise NotImplementedError
