from fastapi import APIRouter, Depends, File, Request, UploadFile, status
from sqlalchemy.orm import Session

from database import get_db
from dependencies import PermissionChecker, ViewOnlyGuard, get_current_user
from Models.user import User
from Schemas.doctor_profile_schema import (
    DoctorProfileImageResponse,
    DoctorProfileResponse,
    DoctorProfileUpdate,
)
from Services.audit_helpers import client_ip, user_agent
from Services import doctor_audit_service as doctor_audit
from Services import doctor_profile_service as service

router = APIRouter(prefix="/doctor", tags=["Doctor Profile"])


@router.get(
    "/profile",
    response_model=DoctorProfileResponse,
    status_code=status.HTTP_200_OK,
)
def get_doctor_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("doctor_profile:view")),
):
    return service.get_doctor_profile(db, current_user)


@router.put(
    "/profile",
    response_model=DoctorProfileResponse,
    status_code=status.HTTP_200_OK,
)
def update_doctor_profile(
    data: DoctorProfileUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    view_only: User = Depends(ViewOnlyGuard("doctor")),
    _: bool = Depends(PermissionChecker("doctor_profile:update")),
):
    result = service.update_doctor_profile(db, current_user, data)
    doctor_audit.log_doctor_profile_update(
        db,
        actor=current_user,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
        fields=list(data.model_dump(exclude_unset=True).keys()),
    )
    return result


@router.post(
    "/profile/image",
    response_model=DoctorProfileImageResponse,
    status_code=status.HTTP_200_OK,
)
def upload_doctor_profile_image(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    view_only: User = Depends(ViewOnlyGuard("doctor")),
    _: bool = Depends(PermissionChecker("doctor_profile:upload_image")),
):
    result = service.upload_profile_image(db, current_user, file)
    doctor_audit.log_doctor_profile_image_upload(
        db,
        actor=current_user,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
    )
    return result


@router.delete(
    "/profile/image",
    response_model=DoctorProfileImageResponse,
    status_code=status.HTTP_200_OK,
)
def delete_doctor_profile_image(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    view_only: User = Depends(ViewOnlyGuard("doctor")),
    _: bool = Depends(PermissionChecker("doctor_profile:delete_image")),
):
    result = service.delete_profile_image(db, current_user)
    doctor_audit.log_doctor_profile_image_delete(
        db,
        actor=current_user,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
    )
    return result
