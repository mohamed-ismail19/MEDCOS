"""Activity / document-access logging."""
from sqlalchemy.orm import Session

from ..models import ActivityLog, User


def log_activity(db: Session, user: User | None, action: str, target_type: str = "",
                 target_id: int | None = None, detail: str = "", username: str = "") -> None:
    db.add(ActivityLog(
        user_id=user.id if user else None,
        username=user.username if user else username,
        role=user.role if user else "",
        action=action,
        target_type=target_type,
        target_id=target_id,
        detail=detail[:500],
    ))
    db.commit()
