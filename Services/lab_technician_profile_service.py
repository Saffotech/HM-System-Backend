"""Lab technician profile service — GET/PUT profile and image upload/delete."""
import logging
import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Optional
from zoneinfo import ZoneInfo

from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session, joinedload

from Models.lab_technician_profile import LabTechnicianProfile
from Models.user import User
from Schemas.lab_technician_profile_schema import (
    AddressInfo,
    DepartmentInfo,
    EmergencyContactInfo,
    LabTechnicianProfileResponse,
    LabTechnicianProfileUpdate,
    RoleInfo,
    ShiftInfo,
)

logger = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata")
LAB_TECHNICIAN_ROLE = "lab_technician"

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB


def _now():
    return datetime.now(IST)


def _get_upload_dir() -> Path:
    upload_dir = Path(
        os.getenv("LAB_TECHNICIAN_PROFILE_UPLOAD_DIR", "uploads/lab_technician_image")
    )
    upload_dir.mkdir(parents=True, exist_ok=True)
    return upload_dir


def _stored_image_path(filename: str) -> str:
    absolute = (_get_upload_dir() / filename).resolve()
    try:
        return absolute.relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return absolute.as_posix()


def _resolve_image_path(stored_path: str) -> Path:
    upload_dir = _get_upload_dir().resolve()
    candidate = Path(stored_path)
    if not candidate.is_absolute():
        candidate = (Path.cwd() / candidate).resolve()
    else:
        candidate = candidate.resolve()

    if upload_dir not in candidate.parents and candidate != upload_dir:
        raise HTTPException(status_code=400, detail="Invalid profile image path")
    return candidate


def _assert_lab_technician(db: Session, user: User) -> None:
    from Services.module_access_service import assert_role_or_module

    assert_role_or_module(
        db, user, LAB_TECHNICIAN_ROLE, "lab", "Only lab technicians can access this endpoint"
    )


def _normalize_languages(languages: Optional[List[str]]) -> List[str]:
    if languages is None:
        return []
    cleaned: List[str] = []
    seen = set()
    for raw in languages:
        if not isinstance(raw, str):
            continue
        value = raw.strip()
        if not value:
            continue
        key = value.casefold()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(value)
    return cleaned


def to_profile_image_url(stored_path: Optional[str]) -> Optional[str]:
    if not stored_path:
        return None
    return "/" + stored_path.replace("\\", "/").lstrip("/")


def compute_profile_completed(profile: LabTechnicianProfile) -> bool:
    return bool(
        profile.qualification
        and profile.experience_years is not None
        and profile.bio
    )


def compute_profile_completion_percentage(
    user: User, profile: LabTechnicianProfile
) -> int:
    languages = profile.languages if isinstance(profile.languages, list) else []
    checks = [
        bool(user.phone),
        bool(user.phone_code),
        bool(user.address),
        bool(user.city),
        bool(user.state),
        bool(user.country),
        bool(user.postal_code),
        user.date_of_birth is not None,
        user.gender is not None,
        bool(user.emergency_contact_name),
        bool(user.emergency_contact_phone),
        bool(profile.qualification),
        profile.experience_years is not None,
        bool(profile.bio),
        bool(profile.license_number),
        bool(languages),
        bool(profile.profile_image),
    ]
    if not checks:
        return 0
    return int(round(100 * sum(1 for ok in checks if ok) / len(checks)))


def _get_lab_technician_user(db: Session, user_id: int) -> User:
    user = (
        db.query(User)
        .options(
            joinedload(User.role_obj),
            joinedload(User.department),
            joinedload(User.lab_technician_profile),
        )
        .filter(User.id == user_id, User.deleted_at.is_(None))
        .first()
    )
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is inactive")
    _assert_lab_technician(db, user)
    return user


def _get_profile_or_404(db: Session, user: User) -> LabTechnicianProfile:
    profile = user.lab_technician_profile
    if profile:
        return profile
    profile = create_empty_lab_technician_profile(db, user.id)
    db.commit()
    db.refresh(user)
    return user.lab_technician_profile or profile


def _to_response(db: Session, user: User, profile: LabTechnicianProfile) -> LabTechnicianProfileResponse:
    languages = profile.languages if isinstance(profile.languages, list) else []

    department = None
    if user.department:
        department = DepartmentInfo(id=user.department.id, name=user.department.name)

    role = None
    if user.role_obj:
        role = RoleInfo(id=user.role_obj.id, name=user.role_obj.name)

    shift = None
    if profile.shift_name or profile.shift_start_time or profile.shift_end_time:
        shift = ShiftInfo(
            name=profile.shift_name,
            start_time=profile.shift_start_time,
            end_time=profile.shift_end_time,
        )

    from Services.module_access_service import stamp_primary_profile

    return stamp_primary_profile(db, user, LabTechnicianProfileResponse(
        user_id=user.id,
        first_name=user.first_name,
        last_name=user.last_name,
        email=user.email,
        phone=user.phone,
        phone_code=user.phone_code,
        address=AddressInfo(
            line=user.address,
            city=user.city,
            state=user.state,
            country=user.country,
            postal_code=user.postal_code,
        ),
        date_of_birth=user.date_of_birth,
        gender=user.gender,
        emergency_contact=EmergencyContactInfo(
            name=user.emergency_contact_name,
            phone=user.emergency_contact_phone,
        ),
        department=department,
        role=role,
        qualification=profile.qualification,
        license_number=profile.license_number,
        employee_id=profile.employee_id,
        experience_years=profile.experience_years,
        joining_date=profile.joining_date,
        bio=profile.bio,
        languages=languages,
        shift=shift,
        profile_image_url=to_profile_image_url(profile.profile_image),
        is_profile_completed=bool(profile.is_profile_completed),
        profile_completion_percentage=compute_profile_completion_percentage(
            user, profile
        ),
        is_active=bool(user.is_active),
        last_login=user.last_login,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    ))


def get_lab_technician_profile(
    db: Session, current_user: User
) -> LabTechnicianProfileResponse:
    user = _get_lab_technician_user(db, current_user.id)
    profile = _get_profile_or_404(db, user)
    return _to_response(db, user, profile)


def update_lab_technician_profile(
    db: Session,
    current_user: User,
    data: LabTechnicianProfileUpdate,
) -> LabTechnicianProfileResponse:
    user = _get_lab_technician_user(db, current_user.id)
    profile = _get_profile_or_404(db, user)
    updates = data.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")

    profile_fields = ("qualification", "license_number", "experience_years", "bio")
    user_fields = (
        "phone",
        "phone_code",
        "date_of_birth",
        "gender",
    )

    for field in profile_fields:
        if field in updates:
            setattr(profile, field, updates[field])

    if "languages" in updates:
        profile.languages = _normalize_languages(updates["languages"])

    for field in user_fields:
        if field in updates:
            setattr(user, field, updates[field])

    if "address" in updates and updates["address"] is not None:
        address = updates["address"]
        if "line" in address:
            user.address = address["line"]
        if "city" in address:
            user.city = address["city"]
        if "state" in address:
            user.state = address["state"]
        if "country" in address:
            user.country = address["country"]
        if "postal_code" in address:
            user.postal_code = address["postal_code"]

    if "emergency_contact" in updates and updates["emergency_contact"] is not None:
        contact = updates["emergency_contact"]
        if "name" in contact:
            user.emergency_contact_name = contact["name"]
        if "phone" in contact:
            user.emergency_contact_phone = contact["phone"]

    profile.is_profile_completed = compute_profile_completed(profile)
    profile.updated_at = _now()

    db.commit()
    user = _get_lab_technician_user(db, current_user.id)
    profile = _get_profile_or_404(db, user)

    logger.info("Lab technician %s updated profile", current_user.id)
    return _to_response(db, user, profile)


def upload_profile_image(
    db: Session,
    current_user: User,
    file: UploadFile,
) -> dict:
    user = _get_lab_technician_user(db, current_user.id)
    profile = _get_profile_or_404(db, user)

    if not file.filename:
        raise HTTPException(
            status_code=400, detail="Uploaded file must include a filename"
        )

    extension = Path(file.filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only JPG, JPEG, PNG and WEBP images are allowed",
        )

    file.file.seek(0, os.SEEK_END)
    file_size = file.file.tell()
    file.file.seek(0)

    if file_size <= 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if file_size > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File size exceeds 5 MB")
    from Services.image_content import assert_image_matches_extension
    assert_image_matches_extension(file, extension)

    old_file_path = None
    if profile.profile_image:
        try:
            old_file_path = _resolve_image_path(profile.profile_image)
        except HTTPException:
            old_file_path = None

    unique_name = f"{uuid.uuid4()}{extension}"
    stored_path = _stored_image_path(unique_name)
    absolute_path = _get_upload_dir() / unique_name

    try:
        with open(absolute_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except OSError as exc:
        logger.exception(
            "Failed to save profile image for lab technician %s", current_user.id
        )
        raise HTTPException(status_code=500, detail="Failed to save file") from exc

    profile.profile_image = stored_path
    profile.updated_at = _now()

    try:
        db.commit()
        db.refresh(profile)
    except Exception:
        db.rollback()
        if absolute_path.exists():
            try:
                absolute_path.unlink()
            except OSError:
                logger.warning(
                    "Could not remove orphaned profile image %s", absolute_path
                )
        raise

    if old_file_path and old_file_path.exists():
        try:
            old_file_path.unlink()
        except OSError:
            logger.warning("Could not remove old profile image %s", old_file_path)

    logger.info("Lab technician %s uploaded profile image", current_user.id)
    return {
        "message": "Profile image uploaded successfully",
        "profile_image_url": to_profile_image_url(profile.profile_image),
    }


def delete_profile_image(db: Session, current_user: User) -> dict:
    user = _get_lab_technician_user(db, current_user.id)
    profile = _get_profile_or_404(db, user)

    if not profile.profile_image:
        raise HTTPException(status_code=404, detail="No profile image to delete")

    old_path = None
    try:
        old_path = _resolve_image_path(profile.profile_image)
    except HTTPException:
        old_path = None

    profile.profile_image = None
    profile.updated_at = _now()
    db.commit()

    if old_path and old_path.exists():
        try:
            old_path.unlink()
        except OSError:
            logger.warning("Could not remove profile image file %s", old_path)

    logger.info("Lab technician %s deleted profile image", current_user.id)
    return {
        "message": "Profile image deleted successfully",
        "profile_image_url": None,
    }


def create_empty_lab_technician_profile(
    db: Session,
    user_id: int,
) -> LabTechnicianProfile:
    """Create empty lab_technician_profiles row. Caller commits."""
    profile = LabTechnicianProfile(
        user_id=user_id,
        languages=[],
        is_profile_completed=False,
    )
    db.add(profile)
    return profile
