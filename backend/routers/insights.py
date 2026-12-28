"""Dashboard numbers for doctors and staff (no patient content beyond names already visible to them)."""
from collections import Counter
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_roles
from ..models import Document, Patient, User
from ..serializers import user_names
from ..services import timeline as tl

router = APIRouter(prefix="/api/insights", tags=["insights"])


def _brief(d: Document, patients: dict, names: dict) -> dict:
    p = patients.get(d.patient_id)
    return {"id": d.id, "filename": d.filename, "doc_type": d.doc_type, "status": d.status,
            "date": d.doc_date or d.created_at.date().isoformat(), "flags": len(d.flags or []),
            "patient_name": p.full_name if p else None, "patient_mrn": p.mrn if p else None,
            "uploaded_by": names.get(d.uploaded_by), "note": d.verifier_note,
            "subject": (d.extracted or {}).get("subject", {}).get("value")}


@router.get("/summary")
def summary(days: int = Query(30, ge=7, le=90), db: Session = Depends(get_db),
            user: User = Depends(require_roles("doctor", "staff"))):
    names = user_names(db)
    patients = {p.id: p for p in db.query(Patient).all()}
    docs = db.query(Document).all()

    by_status = Counter(d.status for d in docs)
    by_type = Counter(d.doc_type for d in docs)

    today = date.today()
    labels = [(today - timedelta(days=i)).isoformat() for i in range(days - 1, -1, -1)]
    uploaded = Counter(d.created_at.date().isoformat() for d in docs)
    verified = Counter(d.verified_at.date().isoformat() for d in docs if d.verified_at and d.status == "verified")

    hours = [(d.verified_at - d.created_at).total_seconds() / 3600
             for d in docs if d.status == "verified" and d.verified_at]

    waiting = [d for d in docs if d.status in tl.AWAITING_STATES]
    attention = sorted(
        [d for d in docs if d.status == ("submitted" if user.role == "doctor" else "rejected")],
        key=lambda d: (-len(d.flags or []), d.created_at))
    if user.role == "staff":  # staff also see freshly uploaded documents that still need their review
        attention += sorted([d for d in docs if d.status == "pending"], key=lambda d: d.created_at)

    recent_verified = sorted([d for d in docs if d.status == "verified"],
                             key=lambda d: d.verified_at or d.created_at, reverse=True)[:6]

    mine = (sum(1 for d in docs if d.uploaded_by == user.id) if user.role == "staff"
            else sum(1 for d in docs if d.verified_by == user.id))

    return {
        "totals": {"patients": db.query(func.count(Patient.id)).scalar(), "documents": len(docs),
                   "pending": by_status.get("pending", 0), "submitted": by_status.get("submitted", 0),
                   "verified": by_status.get("verified", 0), "rejected": by_status.get("rejected", 0),
                   "flagged": sum(1 for d in waiting if d.flags), "mine": mine},
        "turnaround_hours": round(sum(hours) / len(hours), 1) if hours else None,
        "by_type": [{"type": k, "count": v} for k, v in by_type.most_common()],
        "daily": [{"date": d, "uploaded": uploaded.get(d, 0), "verified": verified.get(d, 0)} for d in labels],
        "attention": [_brief(d, patients, names) for d in attention[:6]],
        "recent_verified": [_brief(d, patients, names) for d in recent_verified],
    }
