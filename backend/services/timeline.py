"""Timeline helpers shared by the patient and global timeline endpoints."""
from datetime import date

from sqlalchemy.orm import Session

from ..models import Document, Patient, TimelineEvent, User

MANUAL_TYPES = ("Visit", "Appointment", "Follow-up", "Note")
AWAITING_STATES = ("pending", "submitted", "rejected")


def event_out(e: TimelineEvent, doc: Document | None, patient: Patient | None, names: dict) -> dict:
    ex = (doc.extracted or {}) if doc else {}
    return {
        "id": e.id, "date": e.event_date, "type": e.event_type, "title": e.title, "detail": e.detail,
        "document_id": e.document_id, "manual": e.document_id is None and e.event_type in MANUAL_TYPES,
        "upcoming": e.event_date > date.today().isoformat(),
        "patient_id": e.patient_id, "patient_name": patient.full_name if patient else "",
        "mrn": patient.mrn if patient else "",
        "filename": doc.filename if doc else None,
        "doctor": ex.get("doctor", {}).get("value"),
        "department": ex.get("department", {}).get("value"),
        "verified_by": names.get(doc.verified_by) if doc else None,
        "doc_status": doc.status if doc else None,
    }


def awaiting_out(d: Document, patient: Patient | None, names: dict) -> dict:
    ex = d.extracted or {}
    return {
        "id": d.id, "doc_type": d.doc_type, "date": d.doc_date or d.created_at.date().isoformat(),
        "title": ex.get("subject", {}).get("value") or d.doc_type, "status": d.status,
        "filename": d.filename, "flags": len(d.flags or []), "note": d.verifier_note,
        "patient_id": d.patient_id, "patient_name": patient.full_name if patient else "",
        "mrn": patient.mrn if patient else "", "uploaded_by": names.get(d.uploaded_by),
        "doctor": ex.get("doctor", {}).get("value"), "department": ex.get("department", {}).get("value"),
    }


def build(db: Session, patient_id: int | None = None, limit: int = 600) -> dict:
    """Events (newest first) + documents still awaiting verification."""
    names = {u.id: u.full_name for u in db.query(User).all()}
    patients = {p.id: p for p in db.query(Patient).all()}

    q = db.query(TimelineEvent)
    dq = db.query(Document).filter(Document.status.in_(AWAITING_STATES), Document.patient_id.isnot(None))
    if patient_id:
        q = q.filter(TimelineEvent.patient_id == patient_id)
        dq = dq.filter(Document.patient_id == patient_id)
    events = q.order_by(TimelineEvent.event_date.desc(), TimelineEvent.id.desc()).limit(limit).all()
    docs = {d.id: d for d in db.query(Document).filter(
        Document.id.in_([e.document_id for e in events if e.document_id]))} if events else {}

    return {
        "events": [event_out(e, docs.get(e.document_id), patients.get(e.patient_id), names) for e in events],
        "awaiting": [awaiting_out(d, patients.get(d.patient_id), names)
                     for d in dq.order_by(Document.created_at.desc()).all()],
    }
