"""Public hospital list for the patient register screen. No login."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from Schemas.tenant_schema import PublicHospitalOut
from Services.tenant_service import list_public_hospitals
from database import get_db

router = APIRouter(prefix="/public", tags=["Public"])


@router.get("/hospitals", response_model=list[PublicHospitalOut])
def public_hospitals(db: Session = Depends(get_db)):
    """Active hospitals only: id, name, and code."""
    return list_public_hospitals(db)
