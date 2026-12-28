"""Turn ORM objects into JSON-friendly dicts."""
from .models import ActivityLog, Document, Patient, User


def user_out(u: User) -> dict:
    return {"id": u.id, "username": u.username, "full_name": u.full_name, "role": u.role,
            "department": u.department, "is_active": u.is_active,
            "created_at": u.created_at.isoformat() if u.created_at else None}


def patient_out(p: Patient, doc_count: int | None = None) -> dict:
    out = {"id": p.id, "mrn": p.mrn, "full_name": p.full_name, "age": p.age, "gender": p.gender,
           "dob": p.dob, "blood_group": p.blood_group, "phone": p.phone, "address": p.address,
           "created_at": p.created_at.isoformat() if p.created_at else None}
    if doc_count is not None:
        out["document_count"] = doc_count
    return out


def document_out(d: Document, names: dict | None = None, include_text: bool = False) -> dict:
    names = names or {}
    out = {
        "id": d.id, "patient_id": d.patient_id, "filename": d.filename, "doc_type": d.doc_type,
        "doc_date": d.doc_date, "ocr_used": d.ocr_used, "extracted": d.extracted or {},
        "flags": d.flags or [], "status": d.status, "verifier_note": d.verifier_note,
        "uploaded_by": names.get(d.uploaded_by), "reviewed_by": names.get(d.reviewed_by),
        "verified_by": names.get(d.verified_by),
        "created_at": d.created_at.isoformat() if d.created_at else None,
        "verified_at": d.verified_at.isoformat() if d.verified_at else None,
    }
    if include_text:
        out["raw_text"] = d.raw_text
    return out


def log_out(a: ActivityLog) -> dict:
    return {"id": a.id, "username": a.username, "role": a.role, "action": a.action,
            "target_type": a.target_type, "target_id": a.target_id, "detail": a.detail,
            "created_at": a.created_at.isoformat() if a.created_at else None}


def user_names(db) -> dict:
    return {u.id: u.full_name for u in db.query(User).all()}
