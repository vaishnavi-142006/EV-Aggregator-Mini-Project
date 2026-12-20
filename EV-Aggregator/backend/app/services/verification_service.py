"""Academic verification. Store expanded attestations in the existing audit trail."""

import json
from sqlalchemy.orm import Session

from app.models.host import HostVerification
from app.models.system import AuditLog
from app.utils.file_upload import get_upload_path

SAFETY_CHECKS = (
    "safety_earthing_ok",
    "safety_mcb_ok",
    "safety_weatherproof_ok",
    "safety_dedicated_circuit_ok",
    "safety_earth_leakage_ok",
    "safety_weather_cable_ok",
    "consent_accepted",
)


def safety_records(db: Session, applications):
    ids = [str(v.id) for v in applications]
    if not ids:
        return {}
    rows = db.query(AuditLog.entity_id, AuditLog.details).filter(
        AuditLog.entity_type == "host_verification",
        AuditLog.entity_id.in_(ids),
        AuditLog.action == "HOST_VERIFICATION_SUBMITTED",
    )
    results = {}
    for key, details in rows:
        try:
            data = json.loads(details or "{}")
        except (TypeError, ValueError):
            continue
        if isinstance(data, dict) and isinstance(data.get("checks"), dict):
            results[int(key)] = data["checks"]
    return results


def safety_confirmed(v: HostVerification, records) -> bool:
    checks = records.get(v.id, {})
    return (
        v.consent_accepted
        and v.safety_earthing_ok
        and v.safety_mcb_ok
        and v.safety_weatherproof_ok
        and all(checks.get(k) is True for k in SAFETY_CHECKS)
    )


def on_disk(v, doc) -> bool:
    path = get_upload_path(f"verifications/{v.host_id}", doc.stored_filename)
    try:
        return path.is_file() and path.stat().st_size == doc.file_size_bytes > 0
    except OSError:
        return False


def required_evidence(v: HostVerification):
    # Never accept a document from another application or a PDF in place of a photo.
    result = {}
    for doc in sorted(v.documents, key=lambda d: d.id):
        kind = doc.document_type
        if not doc.is_demo_synthetic or kind not in {"identity_demo_doc", "charger_photo"}:
            continue
        if kind == "charger_photo" and doc.mime_type not in {"image/jpeg", "image/png", "image/webp"}:
            continue
        if on_disk(v, doc):
            result[kind] = doc.id
    return result
