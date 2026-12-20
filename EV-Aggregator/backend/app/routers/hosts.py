from typing import List

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import get_current_host, get_current_user, require_roles
from app.core.exceptions import AppException, ForbiddenError, NotFoundError
from app.database.connection import get_db
from app.models.auth import User
from app.models.host import Host, HostVerification, VerificationDocument
from app.schemas.common import ApiResponse
from app.schemas.host import (
    HostProfileResponse,
    HostProfileUpdateRequest,
    HostVerificationCreateRequest,
    HostVerificationResponse,
    VerificationDocumentResponse,
)
from app.services.audit_service import record_audit_log
from app.services.notification_service import create_notification
from app.services.verification_service import SAFETY_CHECKS, on_disk
from app.utils.file_upload import get_upload_path, save_verified_upload

router = APIRouter(prefix="/hosts", tags=["Hosts & Verification"])


def _serialize_verification(v: HostVerification) -> HostVerificationResponse:
    return HostVerificationResponse(
        id=v.id,
        host_id=v.host_id,
        applicant_name=v.applicant_name,
        contact_phone=v.contact_phone,
        property_type=v.property_type,
        facility_description=v.facility_description,
        parking_details=v.parking_details,
        ownership_declaration=v.ownership_declaration,
        safety_earthing_ok=v.safety_earthing_ok,
        safety_mcb_ok=v.safety_mcb_ok,
        safety_weatherproof_ok=v.safety_weatherproof_ok,
        safety_fire_extinguisher_ok=v.safety_fire_extinguisher_ok,
        consent_accepted=v.consent_accepted,
        is_demo_verification=v.is_demo_verification,
        status=v.status,
        admin_remarks=v.admin_remarks,
        reviewed_at=v.reviewed_at,
        created_at=v.created_at,
        documents=[
            VerificationDocumentResponse(
                id=d.id,
                document_type=d.document_type,
                original_filename=d.original_filename,
                mime_type=d.mime_type,
                file_size_bytes=d.file_size_bytes,
                is_demo_synthetic=d.is_demo_synthetic,
                created_at=d.created_at,
            )
            for d in v.documents
            if on_disk(v, d)
        ],
    )


@router.get("/me", response_model=ApiResponse[HostProfileResponse])
def get_host_profile(host: Host = Depends(get_current_host)):
    return ApiResponse(data=HostProfileResponse.model_validate(host, from_attributes=True))


@router.patch("/me", response_model=ApiResponse[HostProfileResponse])
def update_host_profile(
    payload: HostProfileUpdateRequest,
    host: Host = Depends(get_current_host),
    db: Session = Depends(get_db),
):
    for k, val in payload.model_dump(exclude_unset=True).items():
        setattr(host, k, val)
    db.commit()
    db.refresh(host)
    return ApiResponse(
        message="Host profile updated",
        data=HostProfileResponse.model_validate(host, from_attributes=True),
    )


@router.get("/verification", response_model=ApiResponse[List[HostVerificationResponse]])
def list_my_verifications(
    host: Host = Depends(get_current_host),
    db: Session = Depends(get_db),
):
    records = (
        db.query(HostVerification)
        .options(joinedload(HostVerification.documents))
        .filter(HostVerification.host_id == host.id)
        .order_by(HostVerification.created_at.desc())
        .all()
    )
    return ApiResponse(data=[_serialize_verification(r) for r in records])


@router.post(
    "/verification",
    response_model=ApiResponse[HostVerificationResponse],
    status_code=status.HTTP_201_CREATED,
)
def submit_verification(
    payload: HostVerificationCreateRequest,
    host: Host = Depends(get_current_host),
    db: Session = Depends(get_db),
):
    host = db.query(Host).filter_by(id=host.id).with_for_update().populate_existing().one()
    if host.verification_status == "suspended":
        raise ForbiddenError("Suspended hosts cannot submit verification. Contact administrator.")
    if host.verification_status in {"pending", "approved"}:
        raise AppException("Application already pending or approved. Check the existing application.")
    if not payload.consent_accepted:
        raise AppException("You must accept the verification declaration and consent.")
    checks = {key: getattr(payload, key) for key in SAFETY_CHECKS}
    if not all(checks.values()):
        raise AppException(
            "Confirm the dedicated circuit, earthing, residual-current protection, weather-rated cable and enclosure."
        )
    if not payload.is_demo_verification:
        raise AppException("This project accepts synthetic evidence only.")

    ver = HostVerification(
        host_id=host.id,
        applicant_name=payload.applicant_name,
        contact_phone=payload.contact_phone,
        property_type=payload.property_type,
        facility_description=payload.facility_description,
        parking_details=payload.parking_details,
        ownership_declaration=payload.ownership_declaration,
        safety_earthing_ok=payload.safety_earthing_ok,
        safety_mcb_ok=payload.safety_mcb_ok,
        safety_weatherproof_ok=payload.safety_weatherproof_ok,
        safety_fire_extinguisher_ok=payload.safety_fire_extinguisher_ok,
        consent_accepted=payload.consent_accepted,
        is_demo_verification=payload.is_demo_verification,
        status="pending",
    )
    db.add(ver)
    host.verification_status = "pending"
    host.is_verified_badge = False
    db.flush()

    record_audit_log(
        db,
        action="HOST_VERIFICATION_SUBMITTED",
        entity_type="host_verification",
        entity_id=str(ver.id),
        actor_user_id=host.user_id,
        details={"checks": checks},
    )
    create_notification(
        db,
        user_id=host.user_id,
        event_type="verification_submitted",
        title="Verification Application Submitted",
        message="Your host verification application is under administrator review.",
        related_entity_type="host_verification",
        related_entity_id=ver.id,
    )
    db.commit()
    db.refresh(ver)
    return ApiResponse(message="Verification application submitted", data=_serialize_verification(ver))


@router.post(
    "/verification/{verification_id}/documents",
    response_model=ApiResponse[VerificationDocumentResponse],
    status_code=status.HTTP_201_CREATED,
)
async def upload_verification_document(
    verification_id: int,
    document_type: str = Form(
        ..., pattern="^(charger_photo|identity_demo_doc|safety_doc|ownership_demo_doc)$"
    ),
    is_demo_synthetic: bool = Form(True),
    file: UploadFile = File(...),
    host: Host = Depends(get_current_host),
    db: Session = Depends(get_db),
):
    ver = (
        db.query(HostVerification)
        .filter(HostVerification.id == verification_id, HostVerification.host_id == host.id)
        .with_for_update()
        .first()
    )
    if not ver:
        raise NotFoundError("Verification application not found")

    if ver.status != "pending" or host.verification_status != "pending":
        raise AppException("Only pending applications can receive evidence.", status_code=409)
    if not is_demo_synthetic:
        raise AppException("Only synthetic demonstration documents are permitted.")
    if document_type == "charger_photo" and file.content_type not in {
        "image/jpeg",
        "image/png",
        "image/webp",
    }:
        raise AppException("Upload a JPG, PNG or WEBP charger image.")
    orig_name, stored_name, size_bytes = await save_verified_upload(file, f"verifications/{host.id}")
    if document_type in {"charger_photo", "identity_demo_doc"}:
        subdir = f"verifications/{host.id}"
        current = get_upload_path(subdir, stored_name)
        for prior in ver.documents:
            if (
                prior.document_type in {"charger_photo", "identity_demo_doc"}
                and prior.document_type != document_type
                and size_bytes == prior.file_size_bytes
                and on_disk(ver, prior)
                and get_upload_path(subdir, prior.stored_filename).read_bytes() == current.read_bytes()
            ):
                current.unlink(missing_ok=True)
                raise AppException("Use different files for the sample identity and charger image.")
    doc = VerificationDocument(
        verification_id=ver.id,
        document_type=document_type,
        original_filename=orig_name,
        stored_filename=stored_name,
        mime_type=file.content_type or "application/octet-stream",
        file_size_bytes=size_bytes,
        is_demo_synthetic=is_demo_synthetic,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return ApiResponse(
        message="Document uploaded securely",
        data=VerificationDocumentResponse.model_validate(doc, from_attributes=True),
    )


@router.get("/verification/documents/{doc_id}/download")
def download_verification_document(
    doc_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(VerificationDocument).filter(VerificationDocument.id == doc_id).first()
    if not doc:
        raise NotFoundError("Document not found")
    ver = db.query(HostVerification).filter(HostVerification.id == doc.verification_id).first()
    host = db.query(Host).filter(Host.id == ver.host_id).first() if ver else None
    role_name = current_user.role.name if current_user.role else ""
    if role_name != "admin" and (not host or host.user_id != current_user.id):
        raise ForbiddenError("You are not authorized to access this verification document")

    file_path = get_upload_path(f"verifications/{host.id}", doc.stored_filename)
    if not file_path.exists():
        raise NotFoundError("Stored document file not found on disk")
    return FileResponse(path=str(file_path), filename=doc.original_filename, media_type=doc.mime_type)
