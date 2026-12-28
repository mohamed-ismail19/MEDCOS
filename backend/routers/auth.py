from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import current_user
from ..models import ActivityLog, User
from ..security import create_token, hash_password, verify_password
from ..serializers import log_out, user_out
from ..services.audit import log_activity

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginIn(BaseModel):
    username: str
    password: str
    portal: str  # admin | doctor | staff - which login page was used


@router.post("/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == data.username.strip().lower()).first()
    if not user or not verify_password(data.password, user.password_hash):
        log_activity(db, None, "login_failed", detail=f"portal={data.portal}", username=data.username[:60])
        raise HTTPException(401, "Incorrect username or password")
    if not user.is_active:
        raise HTTPException(403, "This account has been deactivated. Contact the administrator.")
    if user.role != data.portal:
        # Each role has its own login page; a doctor cannot sign in through the admin page, etc.
        log_activity(db, user, "login_wrong_portal", detail=f"portal={data.portal}")
        raise HTTPException(403, f"This account is not a {data.portal} account. Use the correct login page.")
    log_activity(db, user, "login")
    return {"token": create_token(user.id, user.username, user.role), "user": user_out(user)}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)


class PasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


@router.post("/change-password")
def change_password(data: PasswordIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(400, "Your current password is incorrect")
    if data.new_password == data.current_password:
        raise HTTPException(400, "Choose a password different from the current one")
    user.password_hash = hash_password(data.new_password)
    db.commit()
    log_activity(db, user, "password_changed")
    return {"ok": True}


@router.get("/activity")
def my_activity(limit: int = 100, user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = (db.query(ActivityLog).filter(ActivityLog.user_id == user.id)
            .order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc()).limit(min(limit, 300)).all())
    return [log_out(a) for a in rows]
