"""Source-linked retrieval over patient documents (administrative information retrieval only)."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_roles
from ..models import User
from ..services import llm, ml, rag
from ..services.audit import log_activity

router = APIRouter(prefix="/api/rag", tags=["rag"])

DISCLAIMER = ("MEDOCS retrieves and organises information from uploaded synthetic records. "
              "It does not provide diagnoses or clinical decisions.")


class SearchIn(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    patient_id: int | None = None
    verified_only: bool = False
    mode: str = "vocabulary"
    doc_type: str | None = None


@router.get("/models")
def models(_: User = Depends(require_roles("doctor", "staff"))):
    return rag.available_models()


@router.post("/search")
def search(data: SearchIn, db: Session = Depends(get_db), user: User = Depends(require_roles("doctor", "staff"))):
    out = rag.search(db, data.question, data.patient_id, top_k=8, verified_only=data.verified_only,
                     mode=data.mode, doc_type=data.doc_type or None)
    log_activity(db, user, "rag_search", "patient" if data.patient_id else "", data.patient_id,
                 f"[{out['model']}] {data.question[:180]}")
    # answer: our own trained line-ranking model first; Gemini only as an optional extra when a key is configured
    summary, items = ml.compose_answer(data.question, out["results"])
    answer, answered_by = summary, ("MEDOCS answer model (trained by us)" if summary else None)
    if not summary:
        answer = llm.summarize_answer(data.question, out["results"])
        answered_by = "Gemini" if answer else None
    for r in out["results"]:
        r.pop("raw", None)
    return {
        "question": data.question, "model": out["model"], "terms": out["terms"],
        "documents_searched": out["documents_searched"],
        "answer": answer, "answer_items": items, "answered_by": answered_by,
        "sources": out["results"],
        "disclaimer": DISCLAIMER,
    }
