"""Document upload, OCR auto-fill, review and doctor verification workflow.

Workflow:  staff uploads  ->  OCR + auto-fill (pending)  ->  staff reviews/edits + links patient
           ->  submit (submitted)  ->  doctor verifies (verified) or sends back (rejected)  ->  staff fixes
"""
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..config import (ALLOWED_EXTENSIONS, MAX_UPLOAD_MB, STATUS_PENDING, STATUS_REJECTED,
                      STATUS_SUBMITTED, STATUS_VERIFIED, UPLOAD_DIR)
from ..database import get_db
from ..deps import require_roles
from ..models import Document, Patient, TimelineEvent, User
from ..serializers import document_out, patient_out, user_names
from ..services import extractor, llm
from ..services.audit import log_activity
from ..services.ocr import extract_text
from .patients import create_patient

router = APIRouter(prefix="/api/documents", tags=["documents"])
clinical_staff = require_roles("doctor", "staff")
staff_only = require_roles("staff")
doctor_only = require_roles("doctor")

PATIENT_FIELDS = ["full_name", "age", "gender", "dob", "blood_group", "phone", "address"]


def _get_doc(db: Session, doc_id: int) -> Document:
    d = db.get(Document, doc_id)
    if not d:
        raise HTTPException(404, "Document not found")
    return d


def _suggest_patient(db: Session, fields: dict) -> Patient | None:
    mrn = fields.get("mrn", {}).get("value")
    if mrn:
        p = db.query(Patient).filter(Patient.mrn == mrn).first()
        if p:
            return p
    name = fields.get("full_name", {}).get("value")
    if name:
        matches = db.query(Patient).filter(Patient.full_name.ilike(name)).all()
        if len(matches) == 1:
            return matches[0]
    return None


def _refresh_flags(db: Session, d: Document) -> None:
    """Recompute the patient-dependent flags (conflicts with the saved profile, unlinked document)."""
    keep = [f for f in (d.flags or [])
            if "patient record" not in f and not f.startswith("Missing: document is not linked")]
    patient = db.get(Patient, d.patient_id) if d.patient_id else None
    d.flags = keep + extractor.compare_with_patient(d.extracted or {}, patient)
    if not d.patient_id:
        d.flags = d.flags + ["Missing: document is not linked to a patient yet"]


@router.post("/upload", status_code=201)
async def upload(file: UploadFile = File(...), patient_id: int | None = Form(None),
                 db: Session = Depends(get_db), user: User = Depends(staff_only)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, f"Unsupported file type. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}")
    content = await file.read()
    if len(content) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File too large (max {MAX_UPLOAD_MB} MB)")
    if not content:
        raise HTTPException(400, "The file is empty")

    patient = None
    if patient_id:
        patient = db.get(Patient, patient_id)
        if not patient:
            raise HTTPException(404, "Patient not found")

    stored = UPLOAD_DIR / f"{uuid.uuid4().hex}{ext}"
    stored.write_bytes(content)

    try:
        text, ocr_used = extract_text(stored)
    except Exception as exc:
        stored.unlink(missing_ok=True)
        raise HTTPException(422, f"Could not read this document: {exc}")

    fields, flags, doc_date = extractor.extract_fields(text)

    # Optional Gemini pass fills only fields the rules missed
    missing = [k for k in ("full_name", "age", "gender", "dob", "doc_date") if k not in fields]
    for k, v in llm.extract_missing_fields(text, missing).items():
        fields[k] = {"value": v, "confidence": 0.55}
        flags = [f for f in flags if not f.startswith("Missing: " + k.replace("_", " "))]

    if not text.strip():
        flags.append("Check: no readable text found - the scan may be blank or too low quality")

    doc = Document(
        patient_id=patient.id if patient else None, filename=file.filename or stored.name,
        stored_path=str(stored), doc_type=fields.get("doc_type", {}).get("value", "Other"),
        doc_date=doc_date, ocr_used=ocr_used, raw_text=text, extracted=fields, flags=flags,
        status=STATUS_PENDING, uploaded_by=user.id)
    db.add(doc)
    db.commit()
    db.refresh(doc)

    suggestion = None
    if not patient:
        suggestion = _suggest_patient(db, fields)
    _refresh_flags(db, doc)
    db.commit()
    log_activity(db, user, "document_uploaded", "document", doc.id,
                 f"{doc.filename} (OCR={'yes' if ocr_used else 'no'})")

    out = document_out(doc, user_names(db), include_text=True)
    out["suggested_patient"] = patient_out(suggestion) if suggestion else None
    return out


@router.get("")
def list_documents(status: str | None = None, patient_id: int | None = None, q: str = "",
                   doc_type: str | None = None, date_from: str | None = None, date_to: str | None = None,
                   mine: bool = False, limit: int = Query(150, le=300), db: Session = Depends(get_db),
                   user: User = Depends(clinical_staff)):
    query = db.query(Document).outerjoin(Patient, Document.patient_id == Patient.id)
    if status:
        query = query.filter(Document.status == status)
    if patient_id:
        query = query.filter(Document.patient_id == patient_id)
    if doc_type:
        query = query.filter(Document.doc_type == doc_type)
    if date_from:
        query = query.filter(Document.doc_date >= date_from)
    if date_to:
        query = query.filter(Document.doc_date <= date_to)
    if mine:
        query = query.filter(Document.uploaded_by == user.id if user.role == "staff" else Document.verified_by == user.id)
    if q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(or_(Document.filename.ilike(like), Patient.full_name.ilike(like),
                                 Patient.mrn.ilike(like), Document.doc_type.ilike(like)))
    names = user_names(db)
    patients = {p.id: p for p in db.query(Patient).all()}
    out = []
    for d in query.order_by(Document.created_at.desc()).limit(limit).all():
        item = document_out(d, names)
        p = patients.get(d.patient_id)
        item["patient_name"] = p.full_name if p else None
        item["patient_mrn"] = p.mrn if p else None
        out.append(item)
    return out


@router.get("/{doc_id}")
def get_document(doc_id: int, db: Session = Depends(get_db), user: User = Depends(clinical_staff)):
    d = _get_doc(db, doc_id)
    log_activity(db, user, "document_viewed", "document", d.id, d.filename)
    out = document_out(d, user_names(db), include_text=True)
    p = db.get(Patient, d.patient_id) if d.patient_id else None
    out["patient"] = patient_out(p) if p else None
    return out


@router.get("/{doc_id}/file")
def download_file(doc_id: int, db: Session = Depends(get_db), user: User = Depends(clinical_staff)):
    d = _get_doc(db, doc_id)
    path = Path(d.stored_path)
    if not path.exists():
        raise HTTPException(404, "Original file is no longer available")
    log_activity(db, user, "document_downloaded", "document", d.id, d.filename)
    return FileResponse(path, filename=d.filename)


class ReviewIn(BaseModel):
    fields: dict[str, str | int | None] = {}   # field -> corrected value
    doc_type: str | None = None
    doc_date: str | None = None
    patient_id: int | None = None              # link to an existing patient
    create_patient: bool = False               # or create a new profile from the fields


@router.patch("/{doc_id}")
def review(doc_id: int, data: ReviewIn, db: Session = Depends(get_db), user: User = Depends(clinical_staff)):
    d = _get_doc(db, doc_id)
    allowed = {"staff": (STATUS_PENDING, STATUS_REJECTED), "doctor": (STATUS_SUBMITTED,)}[user.role]
    if d.status not in allowed:
        raise HTTPException(409, f"A {user.role} cannot edit a document that is '{d.status}'")

    extracted = dict(d.extracted or {})
    for key, value in data.fields.items():
        if key not in extractor.FIELDS:
            continue
        if value in ("", None):
            extracted.pop(key, None)
        else:
            if key == "age":
                try:
                    value = int(value)
                except (TypeError, ValueError):
                    raise HTTPException(400, "Age must be a number")
            extracted[key] = {"value": value, "confidence": 1.0}   # human-confirmed
    d.extracted = extracted
    if data.doc_type:
        d.doc_type = data.doc_type
        extracted["doc_type"] = {"value": data.doc_type, "confidence": 1.0}
    if data.doc_date is not None:
        iso = extractor.normalize_date(data.doc_date) if data.doc_date else ""
        if data.doc_date and not iso:
            raise HTTPException(400, "Document date not recognised (use yyyy-mm-dd)")
        d.doc_date = iso
        if iso:
            extracted["doc_date"] = {"value": iso, "confidence": 1.0}

    if data.create_patient and not d.patient_id:
        name = extracted.get("full_name", {}).get("value")
        if not name:
            raise HTTPException(400, "A patient name is required to create a profile")
        info = {k: extracted[k]["value"] for k in PATIENT_FIELDS if k in extracted}
        info["age"] = info.get("age") if isinstance(info.get("age"), int) else None
        p = create_patient(db, info, user)
        d.patient_id = p.id
    elif data.patient_id:
        if not db.get(Patient, data.patient_id):
            raise HTTPException(404, "Patient not found")
        d.patient_id = data.patient_id

    d.reviewed_by = user.id if user.role == "staff" else d.reviewed_by
    d.extracted = dict(extracted)  # reassign so JSON change is tracked
    # recompute flags: drop resolved 'Missing/Check' notes for fields now present
    kept = []
    for f in d.flags or []:
        if f.startswith("Missing: patient name") and "full_name" in extracted:
            continue
        if f.startswith("Missing: age") and "age" in extracted:
            continue
        if f.startswith("Missing: gender") and "gender" in extracted:
            continue
        if f.startswith("Missing: document date") and d.doc_date:
            continue
        if f.startswith("Conflict: stated age"):   # re-evaluated below from the corrected values
            continue
        if f.startswith("Check:") or f.startswith("Conflict") and "patient record" in f:
            continue
        if f.startswith("Missing: document is not linked") and d.patient_id:
            continue
        kept.append(f)
    d.flags = kept
    patient = db.get(Patient, d.patient_id) if d.patient_id else None
    d.flags = d.flags + extractor.compare_with_patient(d.extracted, patient)
    dob_v, age_v = extracted.get("dob", {}).get("value"), extracted.get("age", {}).get("value")
    if dob_v and age_v is not None:
        calc = extractor._age_from_dob(str(dob_v))
        if calc is not None and abs(calc - int(age_v)) > 1:
            d.flags = d.flags + [f"Conflict: stated age {age_v} does not match date of birth (calculated {calc})"]
    db.commit()
    log_activity(db, user, "document_reviewed", "document", d.id, d.filename)
    return document_out(d, user_names(db), include_text=True)


@router.post("/{doc_id}/submit")
def submit_for_verification(doc_id: int, db: Session = Depends(get_db), user: User = Depends(staff_only)):
    d = _get_doc(db, doc_id)
    if d.status not in (STATUS_PENDING, STATUS_REJECTED):
        raise HTTPException(409, f"Document is already '{d.status}'")
    if not d.patient_id:
        raise HTTPException(400, "Link the document to a patient before submitting")
    d.status = STATUS_SUBMITTED
    d.reviewed_by = user.id
    d.verifier_note = ""
    db.commit()
    log_activity(db, user, "document_submitted", "document", d.id, d.filename)
    return document_out(d, user_names(db))


class VerifyIn(BaseModel):
    approve: bool
    note: str = ""


@router.post("/{doc_id}/verify")
def verify(doc_id: int, data: VerifyIn, db: Session = Depends(get_db), user: User = Depends(doctor_only)):
    d = _get_doc(db, doc_id)
    if d.status != STATUS_SUBMITTED:
        raise HTTPException(409, "Only submitted documents can be verified")
    if not data.approve and not data.note.strip():
        raise HTTPException(400, "Please add a note explaining what needs to be corrected")

    d.verifier_note = data.note.strip()
    d.verified_by = user.id
    d.verified_at = datetime.now(timezone.utc).replace(tzinfo=None)

    if data.approve:
        d.status = STATUS_VERIFIED
        p = db.get(Patient, d.patient_id)
        # fill blank profile fields from the verified document (never overwrite existing data)
        for key in PATIENT_FIELDS:
            val = d.extracted.get(key, {}).get("value")
            if val not in ("", None) and not getattr(p, key):
                setattr(p, key, val)
        event_date = d.doc_date or d.created_at.date().isoformat()
        db.add(TimelineEvent(
            patient_id=p.id, document_id=d.id, event_date=event_date, event_type=d.doc_type,
            title=d.extracted.get("subject", {}).get("value") or f"{d.doc_type} added",
            detail=f"{d.filename} - verified by {user.full_name}" + (f". Note: {d.verifier_note}" if d.verifier_note else "")))
        log_activity(db, user, "document_verified", "document", d.id, d.filename)
    else:
        d.status = STATUS_REJECTED
        log_activity(db, user, "document_rejected", "document", d.id, d.verifier_note)
    db.commit()
    return document_out(d, user_names(db))
