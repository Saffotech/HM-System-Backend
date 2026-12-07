"""Hospital module switches and per-person extra desks."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from Models.user import User
from Services import audit_service
from Services.module_access_service import (
    access_payload,
    assert_can_manage_grants,
    assert_can_manage_hospital_modules,
    active_departments,
    hospital_catalog,
    replace_user_grants,
    revoke_user_grant,
    set_hospital_modules,
)
from database import get_db
from dependencies import get_current_user

router = APIRouter(prefix="/modules", tags=["Module access"])


class HospitalModuleChange(BaseModel):
    key: str
    enabled: bool


class HospitalModulesUpdate(BaseModel):
    modules: list[HospitalModuleChange] = Field(..., min_length=1)


class StaffModulesUpdate(BaseModel):
    module_keys: list[str] = Field(default_factory=list)


def _staff_in_hospital(db: Session, actor: User, user_id: int) -> User:
    from fastapi import HTTPException

    user = (
        db.query(User)
        .execution_options(include_all_tenants=True)
        .options(joinedload(User.department), joinedload(User.role_obj))
        .filter(User.id == user_id, User.deleted_at.is_(None), User.tenant_id == actor.tenant_id)
        .first()
    )
    if user is None:
        raise HTTPException(status_code=404, detail="Staff member not found")
    return user


@router.get("/catalog")
def get_catalog(db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    assert_can_manage_grants(actor)
    return {
        "modules": hospital_catalog(db, actor.tenant_id),
        "departments": active_departments(db, actor.tenant_id),
    }


@router.put("/hospital")
def update_hospital_modules(
    data: HospitalModulesUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    assert_can_manage_hospital_modules(actor)
    modules = set_hospital_modules(db, actor.tenant_id, [item.model_dump() for item in data.modules])
    audit_service.log_event(
        db,
        actor=actor,
        action="module.hospital_update",
        resource_type="tenant",
        resource_id=actor.tenant_id,
        summary="Updated which modules this hospital offers",
        details={"modules": [item.model_dump() for item in data.modules]},
    )
    return {"modules": modules}


@router.get("/staff/{user_id}")
def get_staff_modules(user_id: int, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    assert_can_manage_grants(actor)
    user = _staff_in_hospital(db, actor, user_id)
    return access_payload(db, user)


@router.put("/staff/{user_id}")
def put_staff_modules(
    user_id: int,
    data: StaffModulesUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    assert_can_manage_grants(actor)
    user = _staff_in_hospital(db, actor, user_id)
    grants = replace_user_grants(db, user, data.module_keys)
    audit_service.log_event(
        db,
        actor=actor,
        action="module.grants_replace",
        resource_type="user",
        resource_id=user.id,
        summary=f"Set extra modules for {user.email}",
        details={"email": user.email, "grants": grants, "primary_role": access_payload(db, user)["primary_role"]},
    )
    return access_payload(db, user)


@router.delete("/staff/{user_id}/{module_key}")
def revoke_staff_module(
    user_id: int,
    module_key: str,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    assert_can_manage_grants(actor)
    user = _staff_in_hospital(db, actor, user_id)
    grants = revoke_user_grant(db, user, module_key)
    audit_service.log_event(
        db,
        actor=actor,
        action="module.grant_revoke",
        resource_type="user",
        resource_id=user.id,
        summary=f"Removed module {module_key} from {user.email}",
        details={"email": user.email, "module": module_key, "grants": grants},
    )
    return access_payload(db, user)
