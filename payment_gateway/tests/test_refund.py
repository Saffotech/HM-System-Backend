from payment_gateway.service.refund_service import _can_refund
from types import SimpleNamespace


def test_patient_cannot_refund():
    user = SimpleNamespace(role_obj=SimpleNamespace(name="patient"))
    assert _can_refund(user) is False


def test_admin_can_refund():
    user = SimpleNamespace(role_obj=SimpleNamespace(name="admin"))
    assert _can_refund(user) is True
