
import os
import uuid
import httpx
from dotenv import load_dotenv

load_dotenv()

app_id = os.getenv("CASHFREE_APP_ID")
secret_key = os.getenv("CASHFREE_SECRET_KEY")
base_url = os.getenv("CASHFREE_BASE_URL")
api_version = os.getenv("CASHFREE_API_VERSION")

if not all([app_id, secret_key, base_url, api_version]):
    raise ValueError("Cashfree configuration is missing")

if base_url.rstrip("/") != "https://sandbox.cashfree.com/pg":
    raise ValueError("Only sandbox testing is allowed")

headers = {
    "x-client-id": app_id,
    "x-client-secret": secret_key,
    "x-api-version": api_version,
    "Content-Type": "application/json"
}

payload = {
    "order_id": f"test_{uuid.uuid4().hex[:12]}",
    "order_amount": 100.00,
    "order_currency": "INR",
    "customer_details": {
        "customer_id": "test_customer_001",
        "customer_name": "Test Patient",
        "customer_email": "test@example.com",
        "customer_phone": "9999999999"
    }
}

try:
    response = httpx.post(
        f"{base_url.rstrip('/')}/orders",
        headers=headers,
        json=payload,
        timeout=30.0
    )

    print("Status Code:", response.status_code)

    if response.is_success:
        data = response.json()

        print("Order ID:", data.get("order_id"))
        print("Order Amount:", data.get("order_amount"))
        print("Order Status:", data.get("order_status"))
        print(
            "Payment Session Received:",
            bool(data.get("payment_session_id"))
        )
    else:
        print("Error:", response.text)

except httpx.RequestError as error:
    print("Connection Error:", error)
