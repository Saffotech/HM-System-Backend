"""Shared API error response models.

Successful responses stay on their own schemas. These models describe
errors only, including the optional CRM duplicate-hospital metadata.
"""

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class FieldError(BaseModel):
    """One safe validation problem. Never includes the submitted value."""

    field: str
    message: str


class ErrorResponse(BaseModel):
    """Standard error body for API failures."""

    model_config = ConfigDict(extra="ignore")

    detail: str
    code: str
    errors: list[FieldError] = Field(default_factory=list)
    meta: Optional[dict[str, Any]] = None


class DuplicateHospitalMeta(BaseModel):
    """Authorized duplicate matches returned to CRM staff."""

    model_config = ConfigDict(extra="allow")

    matches: list[dict[str, Any]] = Field(default_factory=list)


class DuplicateHospitalErrorResponse(BaseModel):
    """409 body for creating a lead that matches an existing hospital or lead."""

    detail: str
    code: str
    errors: list[FieldError] = Field(default_factory=list)
    meta: DuplicateHospitalMeta
