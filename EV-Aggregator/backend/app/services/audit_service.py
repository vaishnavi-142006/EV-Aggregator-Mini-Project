import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.system import AuditLog


def record_audit_log(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: Optional[str] = None,
    actor_user_id: Optional[int] = None,
    ip_address: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
) -> AuditLog:
    """Persist an immutable audit trail entry."""
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        ip_address=ip_address,
        details=json.dumps(details or {}, default=str),
    )
    db.add(entry)
    return entry
