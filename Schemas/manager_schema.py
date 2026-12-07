from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class StaffListItem(BaseModel):
    id: int
    first_name: str
    last_name: Optional[str] = None
    # Use str (not EmailStr): response serialization must not 500 on legacy/dev emails
    email: str
    role_id: Optional[int] = None
    role_name: Optional[str] = None
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    is_active: bool
    employee_id: Optional[str] = None
    last_login: Optional[datetime] = None
    created_at: Optional[datetime] = None


class StaffListResponse(BaseModel):
    total: int
    page: int
    limit: int
    staff: List[StaffListItem]


class StaffDetailOut(StaffListItem):
    phone: Optional[str] = None
    login_count: int = 0
    # Role-profile Account fields (admin managed)
    joining_date: Optional[date] = None
    shift_name: Optional[str] = None
    shift_start_time: Optional[str] = None
    shift_end_time: Optional[str] = None
    supports_shift: bool = False


class StaffActivateRequest(BaseModel):
    is_active: bool


class StaffUpdateRequest(BaseModel):
    """Admin-managed staff fields only. Email / is_active / metrics cannot be patched here."""

    model_config = ConfigDict(extra="forbid")

    first_name: Optional[str] = None
    last_name: Optional[str] = None
    role_id: Optional[int] = None
    department_id: Optional[int] = None
    phone: Optional[str] = None
    employee_id: Optional[str] = Field(default=None, max_length=50)
    joining_date: Optional[date] = None
    shift_name: Optional[str] = Field(default=None, max_length=100)
    shift_start_time: Optional[str] = Field(default=None, max_length=10)
    shift_end_time: Optional[str] = Field(default=None, max_length=10)
    module_keys: Optional[List[str]] = None


class StaffActionResponse(BaseModel):
    message: str
    user_id: int


class StaffByRoleItem(BaseModel):
    role_id: int
    role_name: str
    count: int


class ManagerDashboardResponse(BaseModel):
    total_staff: int
    active_staff: int
    inactive_staff: int
    total_departments: int
    total_roles: int
    staff_by_role: List[StaffByRoleItem]
