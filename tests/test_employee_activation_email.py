"""Employee activation mail. The provider and database are mocked."""
import inspect
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from Services.admin_users_service import activate_staff
from Services.auth_service import register_staff
from Services.hospital_admin_email_service import (
    employee_activation_still_allowed,
    queue_employee_activation,
)
from Services.platform_staff_service import create_platform_staff


def _user(**overrides):
    data = dict(
        id=8,
        is_active=True,
        email="nurse@hospital.test",
        tenant_id=4,
        role_id=3,
        role_obj=SimpleNamespace(name="nurse"),
        department_id=None,
        first_name="Asha",
        last_name="Rao",
        deleted_at=None,
    )
    data.update(overrides)
    return SimpleNamespace(**data)


def _db(found=None):
    db = MagicMock()
    db.info = {}
    query = db.query.return_value
    query.filter.return_value.first.return_value = found
    query.execution_options.return_value.filter.return_value.first.return_value = found
    nested = MagicMock()
    db.begin_nested.return_value = nested
    nested.__enter__.return_value = nested
    nested.__exit__.return_value = False
    return db


class EmployeeActivationEmailTests(unittest.TestCase):
    @patch("Services.employee_id_service._employee_id_for_user", return_value="EMP0008")
    @patch("Services.hospital_admin_email_service.queue_job")
    def test_hospital_registration_queues_once(self, queue_job, _employee_id):
        queue_job.return_value = SimpleNamespace(id=21)
        user = _user()
        db = _db(SimpleNamespace(name="City Hospital"))
        queue_employee_activation(db, user, "TempPass1")
        queue_employee_activation(db, user, "TempPass1")
        self.assertEqual(queue_job.call_count, 2)
        first = queue_job.call_args_list[0].kwargs
        second = queue_job.call_args_list[1].kwargs
        self.assertEqual(first["job_type"], "hospital_employee_activation")
        self.assertEqual(first["template_name"], "auth/hospital_employee_activation.html")
        self.assertEqual(first["idempotency_key"], "employee_activation:8")
        self.assertEqual(second["idempotency_key"], first["idempotency_key"])
        self.assertEqual(first["template_context"]["initial_password"], "TempPass1")
        self.assertEqual(first["template_context"]["employee_email"], "nurse@hospital.test")
        self.assertEqual(first["template_context"]["hospital_name"], "City Hospital")
        self.assertEqual(first["template_context"]["tenant_id"], 4)

    @patch("Services.employee_id_service._employee_id_for_user", return_value=None)
    @patch("Services.hospital_admin_email_service.queue_job")
    def test_company_registration_queues_company_job(self, queue_job, _employee_id):
        queue_job.return_value = SimpleNamespace(id=22)
        user = _user(
            id=3,
            email="crm@saffocare.test",
            tenant_id=None,
            role_obj=SimpleNamespace(name="crm"),
        )
        queue_employee_activation(_db(), user)
        queued = queue_job.call_args.kwargs
        self.assertEqual(queued["job_type"], "company_employee_activation")
        self.assertEqual(queued["idempotency_key"], "employee_activation:3")
        self.assertEqual(queued["template_context"]["tenant_id"], None)

    @patch("Services.hospital_admin_email_service.queue_job")
    def test_excluded_roles_and_missing_email_do_not_queue(self, queue_job):
        for role_name, tenant_id in (
            ("admin", 4),
            ("patient", 4),
            ("platform_admin", None),
            ("doctor", None),
            ("crm", 4),
        ):
            queue_employee_activation(
                _db(SimpleNamespace(name="City Hospital")),
                _user(role_obj=SimpleNamespace(name=role_name), tenant_id=tenant_id),
            )
        queue_employee_activation(_db(), _user(email=""))
        queue_employee_activation(_db(), _user(email="not-an-email"))
        queue_employee_activation(_db(None), _user())
        queue_job.assert_not_called()

    def test_reactivation_is_not_a_welcome_trigger(self):
        self.assertNotIn("queue_employee_activation", inspect.getsource(activate_staff))
        self.assertIn("queue_employee_activation", inspect.getsource(register_staff))
        self.assertIn("queue_employee_activation", inspect.getsource(create_platform_staff))

    def test_stale_recipient_inactive_account_and_wrong_tenant_are_blocked(self):
        user = _user(email="new@hospital.test")
        job = SimpleNamespace(
            job_type="hospital_employee_activation",
            recipient_email="nurse@hospital.test",
        )
        reason = employee_activation_still_allowed(
            _db(user),
            job,
            {"user_id": user.id, "tenant_id": 4, "role_name": "nurse"},
        )
        self.assertIn("email", reason.lower())

        inactive = _user(is_active=False)
        reason = employee_activation_still_allowed(
            _db(inactive),
            SimpleNamespace(job_type="hospital_employee_activation", recipient_email=inactive.email),
            {"user_id": inactive.id, "tenant_id": 4, "role_name": "nurse"},
        )
        self.assertIn("not active", reason.lower())

        moved = _user(tenant_id=9)
        reason = employee_activation_still_allowed(
            _db(moved),
            SimpleNamespace(job_type="hospital_employee_activation", recipient_email=moved.email),
            {"user_id": moved.id, "tenant_id": 4, "role_name": "nurse"},
        )
        self.assertIn("hospital", reason.lower())

    @patch("Services.employee_id_service._employee_id_for_user", return_value=None)
    @patch("Services.hospital_admin_email_service.queue_job", side_effect=RuntimeError("provider down"))
    def test_provider_failure_rolls_back_only_the_email_savepoint(self, _queue_job, _employee_id):
        db = _db(SimpleNamespace(name="City Hospital"))
        queue_employee_activation(db, _user())
        db.begin_nested.return_value.__exit__.assert_called()


if __name__ == "__main__":
    unittest.main()
