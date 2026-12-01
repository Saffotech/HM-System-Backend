"""Deactivation and reactivation mail. Provider and database are mocked."""
import inspect
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from Email.Services.email_template_service import render
from Routers.auth import login, refresh_tokens
from Services.admin_users_service import activate_staff
from Services.auth_service import register_staff
from Services.hospital_admin_email_service import (
    employee_status_change,
    employee_status_still_allowed,
    queue_employee_status_email,
)
from Services.platform_staff_service import create_platform_staff
from dependencies import get_current_user


def _user(**overrides):
    data = dict(
        id=8,
        is_active=False,
        email="nurse@hospital.test",
        tenant_id=4,
        role_id=3,
        role_obj=SimpleNamespace(name="nurse"),
        department_id=None,
        first_name="Asha",
        last_name="Rao",
        deleted_at=None,
        token_version=3,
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


class EmployeeStatusEmailTests(unittest.TestCase):
    def test_same_status_does_not_change(self):
        self.assertIsNone(employee_status_change(True, True))
        self.assertIsNone(employee_status_change(False, False))
        self.assertEqual(employee_status_change(True, False), "deactivated")
        self.assertEqual(employee_status_change(False, True), "reactivated")

    @patch("Services.employee_id_service._employee_id_for_user", return_value="EMP0008")
    @patch("Services.hospital_admin_email_service.queue_job")
    def test_hospital_and_company_cycles_use_distinct_keys(self, queue_job, _employee_id):
        queue_job.return_value = SimpleNamespace(id=1)
        hospital = _db(SimpleNamespace(name="City Hospital"))
        inactive = _user(is_active=False, token_version=3)
        queue_employee_status_email(hospital, inactive)
        active = _user(is_active=True, token_version=4)
        queue_employee_status_email(hospital, active)
        company = _user(
            id=2,
            is_active=False,
            email="crm@saffocare.test",
            tenant_id=None,
            role_obj=SimpleNamespace(name="legal_finance"),
            token_version=1,
        )
        queue_employee_status_email(_db(), company)
        company.is_active = True
        company.token_version = 2
        queue_employee_status_email(_db(), company)
        keys = [call.kwargs["idempotency_key"] for call in queue_job.call_args_list]
        types = [call.kwargs["job_type"] for call in queue_job.call_args_list]
        self.assertEqual(
            types,
            [
                "hospital_employee_deactivated",
                "hospital_employee_reactivated",
                "company_employee_deactivated",
                "company_employee_reactivated",
            ],
        )
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(keys[0], "employee_status:8:3")
        self.assertEqual(keys[1], "employee_status:8:4")
        self.assertNotIn("password", queue_job.call_args_list[1].kwargs["template_context"])
        self.assertIn("login_url", queue_job.call_args_list[1].kwargs["template_context"])
        self.assertNotIn("login_url", queue_job.call_args_list[0].kwargs["template_context"])

    @patch("Services.hospital_admin_email_service.queue_job")
    def test_missing_email_excluded_roles_and_wrong_tenant_do_not_queue(self, queue_job):
        hospital = SimpleNamespace(name="City Hospital")
        for role_name, tenant_id in (
            ("admin", 4),
            ("patient", 4),
            ("platform_admin", None),
            ("nurse", None),
            ("crm", 4),
        ):
            queue_employee_status_email(
                _db(hospital),
                _user(role_obj=SimpleNamespace(name=role_name), tenant_id=tenant_id),
            )
        queue_employee_status_email(_db(hospital), _user(email=""))
        queue_employee_status_email(_db(None), _user())
        queue_job.assert_not_called()

    def test_outdated_status_changed_email_and_wrong_hospital_are_cancelled(self):
        user = _user(is_active=True, token_version=5, email="new@hospital.test")
        job = SimpleNamespace(job_type="hospital_employee_deactivated", recipient_email="nurse@hospital.test")
        context = {"user_id": 8, "tenant_id": 4, "role_name": "nurse", "status_version": 3}
        self.assertIn("email", employee_status_still_allowed(_db(user), job, context).lower())

        user.email = "nurse@hospital.test"
        self.assertIn("later", employee_status_still_allowed(_db(user), job, context).lower())

        user.token_version = 3
        user.is_active = True
        self.assertIn("active", employee_status_still_allowed(_db(user), job, context).lower())

        user.is_active = False
        user.tenant_id = 9
        self.assertIn("hospital", employee_status_still_allowed(_db(user), job, context).lower())

        reactivated = SimpleNamespace(job_type="hospital_employee_reactivated", recipient_email=user.email)
        user.tenant_id = 4
        user.is_active = False
        user.token_version = 3
        self.assertIn("inactive", employee_status_still_allowed(_db(user), reactivated, context).lower())

    @patch("Services.employee_id_service._employee_id_for_user", return_value=None)
    @patch("Services.hospital_admin_email_service.queue_job", side_effect=RuntimeError("provider down"))
    def test_provider_failure_stays_inside_the_savepoint(self, _queue_job, _employee_id):
        db = _db(SimpleNamespace(name="City Hospital"))
        queue_employee_status_email(db, _user())
        db.begin_nested.return_value.__exit__.assert_called()

    def test_welcome_registration_path_is_unchanged(self):
        self.assertIn("queue_employee_activation", inspect.getsource(register_staff))
        self.assertIn("queue_employee_activation", inspect.getsource(create_platform_staff))
        self.assertNotIn("queue_employee_activation", inspect.getsource(activate_staff))
        self.assertIn("queue_employee_status_email", inspect.getsource(activate_staff))
        self.assertIn("employee_status_change", inspect.getsource(activate_staff))

    def test_templates_render_without_a_password(self):
        common = {
            "employee_name": "Asha Rao",
            "employee_email": "nurse@hospital.test",
            "employee_id": "EMP0008",
            "role_name": "nurse",
            "department_name": "Ward",
            "organization_name": "City Hospital",
            "account_status": "Inactive",
        }
        deactivated = render("auth/employee_deactivated.html", common)
        reactivated = render(
            "auth/employee_reactivated.html",
            {**common, "account_status": "Active", "login_url": "https://app.example/login"},
        )
        self.assertNotIn("password", deactivated.lower())
        self.assertNotIn("http", deactivated.lower())
        self.assertIn("https://app.example/login", reactivated)
        self.assertIn("City Hospital", deactivated)

    def test_inactive_sessions_are_rejected_and_old_tokens_stay_stale(self):
        login_source = inspect.getsource(login)
        refresh_source = inspect.getsource(refresh_tokens)
        current_source = inspect.getsource(get_current_user)
        self.assertIn("not user.is_active", login_source)
        self.assertIn("not user.is_active", refresh_source)
        self.assertIn("not user.is_active", current_source)
        self.assertIn("_reject_if_token_stale", current_source)
        self.assertIn("token_version", inspect.getsource(activate_staff))


if __name__ == "__main__":
    unittest.main()
