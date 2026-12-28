"""Hospital-wide timeline feed (doctor + staff). Per-patient filtering via ?patient_id=."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_roles
from ..models import User
from ..services import timeline as tl

router = APIRouter(prefix="/api/timeline", tags=["timeline"])


@router.get("")
def feed(patient_id: int | None = None, db: Session = Depends(get_db),
         _: User = Depends(require_roles("doctor", "staff"))):
    return tl.build(db, patient_id)
