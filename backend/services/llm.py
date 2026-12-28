"""Optional Gemini integration. MEDOCS works fully offline without it."""
import json
import re

import httpx

from ..config import GEMINI_API_KEY, GEMINI_MODEL

_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def enabled() -> bool:
    return bool(GEMINI_API_KEY)


def _call(prompt: str, json_mode: bool = False, timeout: float = 30.0) -> str:
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.1}}
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"
    r = httpx.post(_URL.format(model=GEMINI_MODEL), params={"key": GEMINI_API_KEY}, json=body, timeout=timeout)
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"]


def extract_missing_fields(text: str, missing: list[str]) -> dict:
    """Ask Gemini to fill ONLY administrative fields that the rule-based extractor missed."""
    if not enabled() or not missing:
        return {}
    prompt = (
        "You extract administrative fields from a synthetic patient document. "
        "Do NOT interpret clinical content or give medical advice. "
        f"Return a JSON object with only these keys when clearly present: {missing}. "
        "Use ISO dates (yyyy-mm-dd). Omit keys you cannot find.\n\nDOCUMENT:\n" + text[:6000]
    )
    try:
        out = _call(prompt, json_mode=True)
        data = json.loads(re.sub(r"^```(?:json)?|```$", "", out.strip(), flags=re.M).strip())
        return {k: v for k, v in data.items() if k in missing and v not in ("", None)}
    except Exception:
        return {}


def summarize_answer(question: str, passages: list[dict]) -> str | None:
    """Short administrative answer grounded ONLY in the retrieved passages."""
    if not enabled() or not passages:
        return None
    ctx = "\n\n".join(f"[Source {i + 1}: {p['filename']}]\n{p['text']}" for i, p in enumerate(passages))
    prompt = (
        "Answer the question using ONLY the sources below. Cite as [Source n]. "
        "This is administrative record retrieval - make no clinical judgements or recommendations. "
        "If the sources do not contain the answer, say so.\n\n"
        f"QUESTION: {question}\n\nSOURCES:\n{ctx}"
    )
    try:
        return _call(prompt).strip()
    except Exception:
        return None
