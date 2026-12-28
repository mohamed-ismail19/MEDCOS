"""Create demo users, 8 synthetic patients and ~19 generated documents in every workflow state.

    python -m scripts.seed            add anything that is missing
    python -m scripts.seed --reset    wipe the database and demo files, then seed again
"""
import random
import sys
from datetime import date, datetime, time, timedelta

from backend.config import UPLOAD_DIR
from backend.database import Base, SessionLocal, engine
from backend.models import ActivityLog, Document, Patient, TimelineEvent, User
from backend.security import hash_password
from backend.services import extractor

from . import doc_factory as fx
from .demo_data import (DEMO_DOCS, DEMO_ENTRIES, DEMO_PATIENTS, DEMO_USERS, DOCTOR_USERNAME)


def _at(d: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(d, time(hour, minute))


def _log(db, user, action, when, target_type="", target_id=None, detail=""):
    db.add(ActivityLog(user_id=user.id if user else None, username=user.username if user else "",
                       role=user.role if user else "", action=action, target_type=target_type,
                       target_id=target_id, detail=detail[:500], created_at=when))


def reset_everything():
    Base.metadata.drop_all(bind=engine)
    for f in UPLOAD_DIR.glob("demo_*"):
        f.unlink(missing_ok=True)


def main(reset: bool = False):
    if reset:
        reset_everything()
    Base.metadata.create_all(bind=engine)
    today = date.today()
    rnd = random.Random(11)
    db = SessionLocal()
    try:
        # ------------------------------------------------------------ users
        users = {}
        for username, name, role, dept, pw in DEMO_USERS:
            u = db.query(User).filter_by(username=username).first()
            if not u:
                u = User(username=username, full_name=name, role=role, department=dept,
                         password_hash=hash_password(pw), created_at=_at(today - timedelta(days=150), 9))
                db.add(u)
                db.commit()
                _log(db, users.get("admin"), "user_created", _at(today - timedelta(days=150), 9, 30), "user", u.id,
                     f"{username} ({role})")
            users[username] = u
        db.commit()

        # ------------------------------------------------------------ patients
        first_doc = {}
        for spec in DEMO_DOCS:
            m = spec["mrn"] or spec["doc_mrn"]
            first_doc[m] = max(first_doc.get(m, 0), spec["ago"])
        patients = {}
        for info in DEMO_PATIENTS:
            p = db.query(Patient).filter_by(mrn=info["mrn"]).first()
            if not p:
                dob = date.fromisoformat(info["dob"])
                registered = today - timedelta(days=first_doc.get(info["mrn"], 20) + 1)
                p = Patient(age=fx.age_on(dob, today), created_by=users["nurse.priya"].id,
                            created_at=_at(registered, 9, 15), **info)
                db.add(p)
                db.commit()
                db.add(TimelineEvent(patient_id=p.id, event_date=registered.isoformat(), event_type="Registration",
                                     title="Patient profile created", detail="Registered by Priya Nair"))
                db.commit()
            patients[info["mrn"]] = p

        # ------------------------------------------------------------ documents
        for i, spec in enumerate(DEMO_DOCS):
            when = today - timedelta(days=spec["ago"])
            mrn = spec["mrn"] or spec["doc_mrn"]
            patient = patients[mrn]
            pdict = {**next(p for p in DEMO_PATIENTS if p["mrn"] == mrn)}
            stem = f"{spec['type'].lower().replace(' / ', '_').replace(' ', '_')}_{pdict['full_name'].split()[0].lower()}_{when:%Y%m%d}"
            display_name = f"{stem}.{spec['fmt']}"
            if db.query(Document).filter_by(filename=display_name).first():
                continue

            lines = fx.compose(spec, pdict, when, spec.get("age_override"), spec.get("omit", ()))
            text = "\n".join(lines)
            stored = fx.render(UPLOAD_DIR / f"demo_{spec['key']}.{spec['fmt']}", lines, seed=i + 1)
            fields, flags, doc_date = extractor.extract_fields(text)
            status = spec["status"]
            linked = spec["mrn"] is not None

            if status in ("verified", "submitted"):       # a human has confirmed every value
                fields = {k: {**v, "confidence": 1.0} for k, v in fields.items()}
                flags = []
            else:
                if linked:
                    flags = flags + extractor.compare_with_patient(fields, patient)
                else:
                    flags = flags + ["Missing: document is not linked to a patient yet"]
            fields["doc_type"] = {"value": spec["type"], "confidence": 1.0 if status != "pending" else 0.8}

            created = _at(when, 9 + (i * 3) % 7, 5 + (i * 11) % 50)
            uploader = users[spec["uploader"]]
            doctor = users[DOCTOR_USERNAME[spec["doctor"]]] if spec.get("doctor") else users["dr.meera"]
            doc = Document(
                patient_id=patient.id if linked else None, filename=display_name, stored_path=str(stored),
                doc_type=spec["type"], doc_date=doc_date or when.isoformat(),
                ocr_used=spec["fmt"] == "png", raw_text=text, extracted=fields, flags=flags, status=status,
                uploaded_by=uploader.id, created_at=created,
                reviewed_by=uploader.id if status in ("verified", "submitted", "rejected") else None)
            db.add(doc)
            db.commit()

            _log(db, uploader, "document_uploaded", created, "document", doc.id,
                 f"{display_name} (OCR={'yes' if doc.ocr_used else 'no'})")
            if status in ("verified", "submitted", "rejected"):
                _log(db, uploader, "document_reviewed", created + timedelta(minutes=14), "document", doc.id, display_name)
            if status in ("verified", "submitted"):
                _log(db, uploader, "document_submitted", created + timedelta(minutes=22), "document", doc.id, display_name)
            if status in ("verified", "rejected"):
                decided = created + timedelta(hours=3 + (i * 5) % 26)
                doc.verified_by, doc.verified_at = doctor.id, decided
                _log(db, doctor, "document_viewed", decided - timedelta(minutes=9), "document", doc.id, display_name)
                if status == "verified":
                    doc.verifier_note = "Checked against the original."
                    _log(db, doctor, "document_verified", decided, "document", doc.id, display_name)
                    db.add(TimelineEvent(patient_id=patient.id, document_id=doc.id, event_date=doc.doc_date,
                                         event_type=spec["type"], title=spec["subject"],
                                         detail=f"{display_name} - verified by {doctor.full_name}"))
                else:
                    doc.verifier_note = spec.get("note", "Please review and correct.")
                    _log(db, doctor, "document_rejected", decided, "document", doc.id, doc.verifier_note)
            db.commit()

        # ------------------------------------------------------------ manual timeline entries
        for mrn, offset, etype, title, detail, by in DEMO_ENTRIES:
            p = patients[mrn]
            when = (today + timedelta(days=offset)).isoformat()
            exists = db.query(TimelineEvent).filter_by(patient_id=p.id, event_date=when, title=title).first()
            if not exists:
                db.add(TimelineEvent(patient_id=p.id, event_date=when, event_type=etype, title=title,
                                     detail=f"{detail}\nAdded by {users[by].full_name}"))
        db.commit()

        # ------------------------------------------------------------ sign-in history (for logs and charts)
        if db.query(ActivityLog).filter_by(action="login").count() == 0:
            for back in range(0, 21):
                day = today - timedelta(days=back)
                if day.weekday() == 6:      # quiet Sundays
                    continue
                for username, user in users.items():
                    if rnd.random() < (0.9 if user.role != "admin" else 0.35):
                        _log(db, user, "login", _at(day, rnd.randint(8, 10), rnd.randint(0, 59)))
            for back, name, action, portal in [(2, "nurse.kavin", "login_failed", "staff"), (5, "dr.arjun", "login_wrong_portal", "admin"),
                                               (9, "admin", "login_failed", "admin"), (12, "unknown.user", "login_failed", "doctor")]:
                db.add(ActivityLog(username=name, action=action, detail=f"portal={portal}",
                                   created_at=_at(today - timedelta(days=back), 19, 40)))
            db.commit()

        print("Seeded. Demo logins:")
        for username, _, role, _, pw in DEMO_USERS:
            print(f"  {role:7s}  {username:12s}  {pw}")
        print(f"  {db.query(Patient).count()} patients, {db.query(Document).count()} documents, "
              f"{db.query(TimelineEvent).count()} timeline events")
    finally:
        db.close()


if __name__ == "__main__":
    main(reset="--reset" in sys.argv)
