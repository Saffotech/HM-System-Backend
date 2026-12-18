from pathlib import Path
from typing import Literal

from pydantic import BaseModel, PositiveInt, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent


class CashfreeMerchant(BaseModel):
    app_id: str
    secret_key: SecretStr
    environment: Literal["test", "live"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1200
    SESSION_ABSOLUTE_EXPIRE_MINUTES: PositiveInt = 7 * 24 * 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    UPLOAD_ROOT: str = "uploads"
    ENVIRONMENT: str = "development"

    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_SOCKET_TIMEOUT_SECONDS: float = 2.0
    REDIS_CONNECT_TIMEOUT_SECONDS: float = 2.0
    CACHE_TTL_HOSPITALS_SECONDS: int = 300
    CACHE_TTL_DEPARTMENTS_SECONDS: int = 300
    CACHE_TTL_DOCTORS_SECONDS: int = 300
    CACHE_TTL_PLANS_SECONDS: int = 600

    CLIENT_DOCUMENTS_ENABLED: bool = False
    MALWARE_SCAN_ENFORCED: bool = False
    EMAIL_RECOVERY_ENABLED: bool = False

    ZEPTO_API_KEY: str = ""
    ZEPTO_BASE_URL: str = ""
    ZEPTO_SENDER_EMAIL: str = ""
    ZEPTO_SENDER_NAME: str = "SaffoCare"
    FRONTEND_URL: str = "http://localhost:5173"

    DOCUMENT_UPLOAD_LINK_EXPIRY_HOURS: int = 72
    DOCUMENT_MAX_FILE_SIZE_MB: int = 5
    LEGAL_PRIVATE_UPLOAD_DIR: str = "private_uploads/legal_documents"

    EMAIL_REQUEST_TIMEOUT_SECONDS: int = 15
    EMAIL_MAX_RETRIES: int = 3
    EMAIL_RETRY_DELAY_SECONDS: int = 5
    EMAIL_RECOVERY_INTERVAL_SECONDS: int = 60
    EMAIL_PROCESSING_LEASE_SECONDS: int = 120
    EMAIL_PAYLOAD_ENCRYPTION_KEY: str = ""

    PAYMENT_ENABLED: bool = False
    PAYMENT_PROVIDER: str = "cashfree"
    PAYMENT_MODE: str = "test"
    PAYMENT_CURRENCY: str = "INR"
    CASHFREE_APP_ID: str = ""
    CASHFREE_SECRET_KEY: str = ""
    CASHFREE_BASE_URL: str = "https://sandbox.cashfree.com/pg"
    CASHFREE_API_VERSION: str = "2025-01-01"
    CASHFREE_HOSPITAL_ROUTES: dict[int, str] = {}
    CASHFREE_MERCHANT_ACCOUNTS: dict[str, CashfreeMerchant] = {}
    CASHFREE_WEBHOOK_TOLERANCE_SECONDS: int = 300
    PAYMENT_HTTP_TIMEOUT_SECONDS: float = 20.0
    PAYMENT_SETTLEMENT_AUTO_SYNC: bool = True

    @property
    def email_configured(self) -> bool:
        return bool(
            self.ZEPTO_API_KEY.strip()
            and self.ZEPTO_BASE_URL.strip()
            and self.ZEPTO_SENDER_EMAIL.strip()
            and self.EMAIL_PAYLOAD_ENCRYPTION_KEY.strip()
        )


def _validate_settings(value: Settings) -> Settings:
    if value.DOCUMENT_UPLOAD_LINK_EXPIRY_HOURS < 1:
        raise ValueError("DOCUMENT_UPLOAD_LINK_EXPIRY_HOURS must be positive")
    if value.DOCUMENT_MAX_FILE_SIZE_MB < 1:
        raise ValueError("DOCUMENT_MAX_FILE_SIZE_MB must be positive")
    if value.EMAIL_REQUEST_TIMEOUT_SECONDS < 1:
        raise ValueError("EMAIL_REQUEST_TIMEOUT_SECONDS must be positive")
    if value.EMAIL_MAX_RETRIES < 0:
        raise ValueError("EMAIL_MAX_RETRIES must be zero or positive")
    if value.EMAIL_RETRY_DELAY_SECONDS < 1:
        raise ValueError("EMAIL_RETRY_DELAY_SECONDS must be positive")
    if value.REDIS_SOCKET_TIMEOUT_SECONDS <= 0:
        raise ValueError("REDIS_SOCKET_TIMEOUT_SECONDS must be positive")
    if value.REDIS_CONNECT_TIMEOUT_SECONDS <= 0:
        raise ValueError("REDIS_CONNECT_TIMEOUT_SECONDS must be positive")
    for name in (
        "CACHE_TTL_HOSPITALS_SECONDS",
        "CACHE_TTL_DEPARTMENTS_SECONDS",
        "CACHE_TTL_DOCTORS_SECONDS",
        "CACHE_TTL_PLANS_SECONDS",
    ):
        if getattr(value, name) < 1:
            raise ValueError(f"{name} must be positive")
    frontend = (value.FRONTEND_URL or "").strip()
    if value.ENVIRONMENT.lower() == "production":
        if not frontend.startswith("https://"):
            raise ValueError("FRONTEND_URL must use HTTPS in production")
        base = (value.ZEPTO_BASE_URL or "").strip()
        if base and not base.startswith("https://"):
            raise ValueError("ZEPTO_BASE_URL must use HTTPS in production")
    mode = (value.PAYMENT_MODE or "").strip().lower()
    if mode not in {"test", "live"}:
        raise ValueError("PAYMENT_MODE must be test or live")
    currency = (value.PAYMENT_CURRENCY or "").strip().upper()
    if len(currency) != 3:
        raise ValueError("PAYMENT_CURRENCY must be a 3-letter code")
    if value.CASHFREE_WEBHOOK_TOLERANCE_SECONDS < 30:
        raise ValueError("CASHFREE_WEBHOOK_TOLERANCE_SECONDS must be at least 30")
    if value.PAYMENT_HTTP_TIMEOUT_SECONDS <= 0:
        raise ValueError("PAYMENT_HTTP_TIMEOUT_SECONDS must be positive")
    if value.PAYMENT_ENABLED and mode == "live":
        base_url = (value.CASHFREE_BASE_URL or "").rstrip("/")
        if "sandbox" in base_url:
            raise ValueError("Live payments cannot use the Cashfree sandbox URL")
    return value


settings = _validate_settings(Settings())
