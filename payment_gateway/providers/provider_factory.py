"""Select a merchant for a new order or resolve the merchant stored on an existing order."""
import re

from config import settings
from payment_gateway.providers.base_provider import PaymentProvider
from payment_gateway.providers.cashfree_provider import CashfreeProvider, PRODUCTION_BASE, SANDBOX_BASE


class UnsupportedPaymentProvider(RuntimeError):
    pass


def _cashfree(environment: str, alias: str | None = None) -> CashfreeProvider:
    account = settings.CASHFREE_MERCHANT_ACCOUNTS.get(alias) if alias else None
    if alias and (account is None or account.environment != environment):
        raise UnsupportedPaymentProvider("Cashfree merchant route is unavailable in this environment")
    provider = CashfreeProvider(
        app_id=(account.app_id if account else settings.CASHFREE_APP_ID).strip(),
        secret_key=(account.secret_key.get_secret_value() if account else settings.CASHFREE_SECRET_KEY).strip(),
        base_url=(
            (SANDBOX_BASE if environment == "test" else PRODUCTION_BASE)
            if account else settings.CASHFREE_BASE_URL.strip()
        ),
        api_version=settings.CASHFREE_API_VERSION.strip() or "2025-01-01",
        environment=environment,
        timeout_seconds=settings.PAYMENT_HTTP_TIMEOUT_SECONDS,
        webhook_tolerance_seconds=settings.CASHFREE_WEBHOOK_TOLERANCE_SECONDS,
    )
    if account:
        provider.merchant_account = f"cashfree:{environment}:{alias}"
    return provider


def get_provider(
    provider_name: str | None = None, *, tenant_id: int | None = None, scope: str = "company",
) -> PaymentProvider:
    """Provider for a new order. Uses PAYMENT_PROVIDER when no name is given."""
    name = (provider_name or settings.PAYMENT_PROVIDER or "").strip().lower()
    mode = settings.PAYMENT_MODE.strip().lower()
    if name == "cashfree":
        alias = settings.CASHFREE_HOSPITAL_ROUTES.get(tenant_id) if scope == "hospital" else None
        if alias is None and scope == "hospital" and mode == "live":
            raise UnsupportedPaymentProvider("This hospital requires its own Cashfree merchant account")
        if alias is not None:
            if not re.fullmatch(r"[a-z0-9_-]{1,40}", alias):
                raise UnsupportedPaymentProvider("Invalid Cashfree merchant route")
            if list(settings.CASHFREE_HOSPITAL_ROUTES.values()).count(alias) != 1:
                raise UnsupportedPaymentProvider("Cashfree merchant route must belong to one hospital")
            account = settings.CASHFREE_MERCHANT_ACCOUNTS.get(alias)
            if account:
                app_id = account.app_id.strip()
                if app_id == settings.CASHFREE_APP_ID.strip() or sum(
                    entry.app_id.strip() == app_id and entry.environment == mode
                    for entry in settings.CASHFREE_MERCHANT_ACCOUNTS.values()
                ) != 1:
                    raise UnsupportedPaymentProvider("Cashfree credentials must belong to a dedicated merchant route")
        return _cashfree(mode, alias)
    if name == "razorpay":
        raise UnsupportedPaymentProvider(
            "Razorpay is not implemented. Configure PAYMENT_PROVIDER=cashfree."
        )
    raise UnsupportedPaymentProvider(f"Unsupported payment provider: {name or 'unset'}")


def get_provider_for_account(provider_name: str, merchant_account: str) -> PaymentProvider:
    """Provider bound to the merchant account stored on the original order."""
    name = (provider_name or "").strip().lower()
    account = (merchant_account or "").strip().lower()
    if name != "cashfree" or not account.startswith("cashfree:"):
        raise UnsupportedPaymentProvider(
            "This transaction belongs to a provider that is not implemented"
        )
    _, environment, *aliases = account.split(":")
    if len(aliases) > 1 or (aliases and not re.fullmatch(r"[a-z0-9_-]{1,40}", aliases[0])):
        raise UnsupportedPaymentProvider("Invalid Cashfree merchant account")
    if environment not in {"test", "live"}:
        raise UnsupportedPaymentProvider("Unknown merchant account environment")
    if environment != settings.PAYMENT_MODE.strip().lower():
        raise UnsupportedPaymentProvider(
            "This transaction belongs to a different payment environment"
        )
    return _cashfree(environment, aliases[0] if aliases else None)
