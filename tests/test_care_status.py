"""Priority for the patient care_status field."""
import pytest

from Services.patient_portal_service import resolve_care_status


@pytest.mark.parametrize(
    ("flags", "expected"),
    [
        (dict(admitted=True, active_opd=True, booked=True, discharged=True), "ipd_admitted"),
        (dict(admitted=False, active_opd=True, booked=True, discharged=True), "opd"),
        (dict(admitted=False, active_opd=False, booked=True, discharged=True), "opd_booked"),
        (dict(admitted=False, active_opd=False, booked=False, discharged=True), "discharged"),
        (dict(admitted=False, active_opd=False, booked=False, discharged=False), "none"),
    ],
)
def test_care_status_priority(flags, expected):
    assert resolve_care_status(**flags) == expected
