import json

import pytest

from payment_gateway.service import webhook_service


def test_webhook_rejects_unknown_order():
    class Query:
        def filter(self, *_args):
            return self

        def first(self):
            return None

    class DB:
        def query(self, _model):
            return Query()

    with pytest.raises(PermissionError):
        webhook_service.handle_cashfree_webhook(
            DB(),
            json.dumps({"data": {"order": {"order_id": "missing"}}}).encode(),
            {},
        )
