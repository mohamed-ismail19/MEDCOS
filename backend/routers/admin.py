"""Administrator-only endpoints: user management, activity logs, system statistics.

The admin deliberately has NO access to patient documents or clinical content (least privilege).
"""
from collections import Counter, defaultdict
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import GEMINI_API_KEY, ROLES, UPLOAD_DIR
from ..database import get_db
from ..deps import require_roles
from ..models import ActivityLog, Document, Patient, User
from ..security import hash_password
from ..serializers import log_out, user_out
from ..services.audit import log_activity

router = APIRouter(prefix="/api/admin", tags=["admin"])
admin_only = require_roles("admin")


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=60)
    full_name: str = Field(min_length=2, max_length=120)
    role: str
    department: str = ""
    password: str = Field(min_length=8, max_length=128)


class UserUpdate(BaseModel):
    full_name: str | None = None
    department: str | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)


@router.get("/users")
def list_users(role: str | None = None, db: Session = Depends(get_db), _: User = Depends(admin_only)):
    q = db.query(User)
    if role:
        q = q.filter(User.role == role)
    return [user_out(u) for u in q.order_by(User.role, User.full_name).all()]


@router.post("/users", status_code=201)
def create_user(data: UserCreate, db: Session = Depends(get_db), admin: User = Depends(admin_only)):
    if data.role not in ROLES:
        raise HTTPException(400, "Role must be admin, doctor or staff")
    username = data.username.strip().lower()
    if db.query(User).filter(User.username == username).first():
        raise HTTPException(409, "Username already exists")
    u = User(username=username, full_name=data.full_name.strip(), role=data.role,
             department=data.department.strip(), password_hash=hash_password(data.password))
    db.add(u)
    db.commit()
    db.refresh(u)
    log_activity(db, admin, "user_created", "user", u.id, f"{u.username} ({u.role})")
    return user_out(u)


@router.patch("/users/{user_id}")
def update_user(user_id: int, data: UserUpdate, db: Session = Depends(get_db), admin: User = Depends(admin_only)):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "User not found")
    if data.is_active is False and u.id == admin.id:
        raise HTTPException(400, "You cannot deactivate your own account")
    changes = []
    if data.full_name:
        u.full_name = data.full_name.strip()
        changes.append("name")
    if data.department is not None:
        u.department = data.department.strip()
        changes.append("department")
    if data.is_active is not None:
        u.is_active = data.is_active
        changes.append("activated" if data.is_active else "deactivated")
    if data.password:
        u.password_hash = hash_password(data.password)
        changes.append("password reset")
    db.commit()
    log_activity(db, admin, "user_updated", "user", u.id, f"{u.username}: {', '.join(changes) or 'no change'}")
    return user_out(u)


@router.get("/logs")
def logs(limit: int = Query(100, le=500), action: str | None = None, username: str | None = None,
         db: Session = Depends(get_db), _: User = Depends(admin_only)):
    q = db.query(ActivityLog)
    if action:
        q = q.filter(ActivityLog.action == action)
    if username:
        q = q.filter(ActivityLog.username.ilike(f"%{username}%"))
    return [log_out(a) for a in q.order_by(ActivityLog.id.desc()).limit(limit).all()]


@router.get("/stats")
def stats(db: Session = Depends(get_db), _: User = Depends(admin_only)):
    by_role = dict(db.query(User.role, func.count(User.id)).group_by(User.role).all())
    by_status = dict(db.query(Document.status, func.count(Document.id)).group_by(Document.status).all())
    return {
        "users": {"admin": by_role.get("admin", 0), "doctor": by_role.get("doctor", 0),
                  "staff": by_role.get("staff", 0)},
        "patients": db.query(func.count(Patient.id)).scalar(),
        "documents": {"total": sum(by_status.values()), "pending": by_status.get("pending", 0),
                      "submitted": by_status.get("submitted", 0), "verified": by_status.get("verified", 0),
                      "rejected": by_status.get("rejected", 0)},
        "failed_logins": db.query(func.count(ActivityLog.id)).filter(
            ActivityLog.action.in_(["login_failed", "login_wrong_portal"])).scalar(),
    }


@router.get("/reports")
def reports(days: int = Query(30, ge=7, le=90), db: Session = Depends(get_db), _: User = Depends(admin_only)):
    """Aggregated workload figures only - no patient names or document content."""
    today = date.today()
    labels = [(today - timedelta(days=i)).isoformat() for i in range(days - 1, -1, -1)]
    docs = db.query(Document).all()
    users = {u.id: u for u in db.query(User).all()}

    up = Counter(d.created_at.date().isoformat() for d in docs)
    ver = Counter(d.verified_at.date().isoformat() for d in docs if d.verified_at and d.status == "verified")
    logins = Counter(a.created_at.date().isoformat() for a in
                     db.query(ActivityLog).filter(ActivityLog.action == "login").all())
    failed = Counter(a.created_at.date().isoformat() for a in
                     db.query(ActivityLog).filter(ActivityLog.action.in_(["login_failed", "login_wrong_portal"])).all())

    staff_rows, doctor_rows = [], []
    per_staff = defaultdict(list)
    per_doc = defaultdict(list)
    for d in docs:
        if d.uploaded_by:
            per_staff[d.uploaded_by].append(d)
        if d.verified_by:
            per_doc[d.verified_by].append(d)
    for u in users.values():
        if u.role == "staff":
            mine = per_staff.get(u.id, [])
            staff_rows.append({"name": u.full_name, "department": u.department, "uploaded": len(mine),
                               "verified": sum(1 for d in mine if d.status == "verified"),
                               "sent_back": sum(1 for d in mine if d.status == "rejected"),
                               "open": sum(1 for d in mine if d.status in ("pending", "submitted"))})
        elif u.role == "doctor":
            mine = per_doc.get(u.id, [])
            hrs = [(d.verified_at - d.created_at).total_seconds() / 3600 for d in mine
                   if d.status == "verified" and d.verified_at]
            doctor_rows.append({"name": u.full_name, "department": u.department,
                                "verified": sum(1 for d in mine if d.status == "verified"),
                                "sent_back": sum(1 for d in mine if d.status == "rejected"),
                                "waiting": sum(1 for d in docs if d.status == "submitted"),
                                "avg_hours": round(sum(hrs) / len(hrs), 1) if hrs else None})
    return {
        "daily": [{"date": d, "uploaded": up.get(d, 0), "verified": ver.get(d, 0),
                   "logins": logins.get(d, 0), "failed": failed.get(d, 0)} for d in labels],
        "by_type": [{"type": k, "count": v} for k, v in Counter(d.doc_type for d in docs).most_common()],
        "staff": sorted(staff_rows, key=lambda r: -r["uploaded"]),
        "doctors": sorted(doctor_rows, key=lambda r: -r["verified"]),
    }


@router.get("/system")
def system(db: Session = Depends(get_db), _: User = Depends(admin_only)):
    try:
        import pytesseract
        ocr = f"Tesseract {pytesseract.get_tesseract_version()}"
    except Exception:
        ocr = ""
    files = [f for f in UPLOAD_DIR.glob("*") if f.is_file()]
    return {
        "database": db.get_bind().dialect.name,
        "ocr": str(ocr) or "not installed",
        "gemini": "enabled" if GEMINI_API_KEY else "off (rule-based extraction in use)",
        "trained_models": __import__("backend.services.ml", fromlist=["status"]).status(),
        "stored_files": len(files),
        "storage_mb": round(sum(f.stat().st_size for f in files) / 1_048_576, 2),
    }
