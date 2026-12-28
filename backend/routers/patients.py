"""Patient profiles and chronological timeline (doctor + staff)."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_roles
from ..models import Document, Patient, TimelineEvent, User
from ..serializers import document_out, patient_out, user_names
from ..services import timeline as tl
from ..services.audit import log_activity

router = APIRouter(prefix="/api/patients", tags=["patients"])
clinical_staff = require_roles("doctor", "staff")


class PatientIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    age: int | None = Field(default=None, ge=0, le=120)
    gender: str = ""
    dob: str = ""
    blood_group: str = ""
    phone: str = ""
    address: str = ""


def next_mrn(db: Session) -> str:
    n = (db.query(func.max(Patient.id)).scalar() or 0) + 1
    mrn = f"MD-{n:06d}"
    while db.query(Patient).filter(Patient.mrn == mrn).first():
        n += 1
        mrn = f"MD-{n:06d}"
    return mrn


def create_patient(db: Session, data: dict, user: User) -> Patient:
    p = Patient(mrn=next_mrn(db), created_by=user.id, **data)
    db.add(p)
    db.commit()
    db.refresh(p)
    db.add(TimelineEvent(patient_id=p.id, event_date=p.created_at.date().isoformat(),
                         event_type="Registration", title="Patient profile created",
                         detail=f"Registered by {user.full_name}"))
    db.commit()
    log_activity(db, user, "patient_created", "patient", p.id, p.mrn)
    return p


@router.get("")
def list_patients(q: str = "", db: Session = Depends(get_db), user: User = Depends(clinical_staff)):
    query = db.query(Patient)
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(or_(Patient.full_name.ilike(like), Patient.mrn.ilike(like), Patient.phone.ilike(like)))
    counts = dict(db.query(Document.patient_id, func.count(Document.id)).group_by(Document.patient_id).all())
    waiting = dict(db.query(Document.patient_id, func.count(Document.id))
                   .filter(Document.status.in_(tl.AWAITING_STATES)).group_by(Document.patient_id).all())
    return [{**patient_out(p, counts.get(p.id, 0)), "awaiting_count": waiting.get(p.id, 0)}
            for p in query.order_by(Patient.full_name).limit(200).all()]


@router.post("", status_code=201)
def add_patient(data: PatientIn, db: Session = Depends(get_db), user: User = Depends(clinical_staff)):
    p = create_patient(db, {**data.model_dump(), "full_name": data.full_name.strip()}, user)
    return patient_out(p, 0)


@router.get("/{patient_id}")
def get_patient(patient_id: int, db: Session = Depends(get_db), user: User = Depends(clinical_staff)):
    p = db.get(Patient, patient_id)
    if not p:
        raise HTTPException(404, "Patient not found")
    log_activity(db, user, "patient_viewed", "patient", p.id, p.mrn)
    names = user_names(db)
    docs = db.query(Document).filter(Document.patient_id == p.id).order_by(Document.created_at.desc()).all()
    return {**patient_out(p, len(docs)), "documents": [document_out(d, names) for d in docs]}


@router.patch("/{patient_id}")
def update_patient(patient_id: int, data: PatientIn, db: Session = Depends(get_db),
                   user: User = Depends(clinical_staff)):
    p = db.get(Patient, patient_id)
    if not p:
        raise HTTPException(404, "Patient not found")
    for k, v in data.model_dump().items():
        setattr(p, k, v.strip() if isinstance(v, str) else v)
    db.commit()
    log_activity(db, user, "patient_updated", "patient", p.id, p.mrn)
    return patient_out(p)


@router.get("/{patient_id}/timeline")
def timeline(patient_id: int, db: Session = Depends(get_db), user: User = Depends(clinical_staff)):
    p = db.get(Patient, patient_id)
    if not p:
        raise HTTPException(404, "Patient not found")
    return {"patient": patient_out(p), **tl.build(db, p.id)}


class EntryIn(BaseModel):
    date: str
    type: str
    title: str = Field(min_length=2, max_length=200)
    detail: str = Field(default="", max_length=1000)


@router.post("/{patient_id}/events", status_code=201)
def add_entry(patient_id: int, data: EntryIn, db: Session = Depends(get_db), user: User = Depends(clinical_staff)):
    p = db.get(Patient, patient_id)
    if not p:
        raise HTTPException(404, "Patient not found")
    if data.type not in tl.MANUAL_TYPES:
        raise HTTPException(400, f"Entry type must be one of: {', '.join(tl.MANUAL_TYPES)}")
    try:
        when = date.fromisoformat(data.date)
    except ValueError:
        raise HTTPException(400, "Date must be in yyyy-mm-dd format")
    detail = (data.detail.strip() + "\n" if data.detail.strip() else "") + f"Added by {user.full_name}"
    e = TimelineEvent(patient_id=p.id, event_date=when.isoformat(), event_type=data.type,
                      title=data.title.strip(), detail=detail)
    db.add(e)
    db.commit()
    log_activity(db, user, "timeline_entry_added", "patient", p.id, f"{data.type}: {data.title.strip()}")
    return {"id": e.id}


@router.delete("/{patient_id}/events/{event_id}")
def delete_entry(patient_id: int, event_id: int, db: Session = Depends(get_db),
                 user: User = Depends(require_roles("doctor"))):
    e = db.get(TimelineEvent, event_id)
    if not e or e.patient_id != patient_id:
        raise HTTPException(404, "Entry not found")
    if e.document_id is not None or e.event_type not in tl.MANUAL_TYPES:
        raise HTTPException(400, "Only manually added entries can be removed")
    db.delete(e)
    db.commit()
    log_activity(db, user, "timeline_entry_removed", "patient", patient_id, e.title)
    return {"ok": True}
