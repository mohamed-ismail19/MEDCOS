"""Strict, source-linked search over patient documents (administrative information retrieval only).

How it works
1. Every document is split into overlapping chunks (90 words, 20 overlap).
2. The question is reduced to its *core terms* (filler such as "readings" or "results" is ignored).
3. A chunk is a candidate ONLY if it contains every core term (close together when they were adjacent in
   the question). Nothing "similar" is shown: if the words are not in the records, the answer is "no match".
4. Candidates are ranked with TF-IDF and the best passage per document is returned with the words that matched.

Search models (predefined, chosen by the user):
  exact       the words as typed
  vocabulary  exact + a built-in medical vocabulary (BP = blood pressure, sugar = glucose, Hb = haemoglobin ...)
  semantic    optional sentence-transformers model (finds related meanings, so it may show related terms)
"""
import math
import re
from collections import Counter

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
from sqlalchemy.orm import Session

from ..models import Document, Patient

CHUNK_WORDS = 90
OVERLAP = 20
WINDOW = 4          # adjacent query words must appear within this many words of each other
SNIPPET_CHARS = 330

# Words that describe *what kind of thing* is wanted, not what to look for.
FILLER = {"reading", "result", "value", "detail", "report", "record", "show", "find", "list", "listed", "give",
          "tell", "level", "data", "information", "info", "patient", "document", "please", "check", "history"}

# Groups of equivalent terms for the medical-vocabulary model. Phrases are space separated.
VOCABULARY = [
    ["blood pressure", "bp", "b p"],
    ["sugar", "blood sugar", "glucose", "fbs", "rbs", "ppbs"],
    ["haemoglobin", "hemoglobin", "hb", "hgb"],
    ["haematocrit", "hematocrit", "pcv"],
    ["hba1c", "a1c", "glycated haemoglobin", "glycosylated haemoglobin"],
    ["cholesterol", "lipid", "lipid profile"],
    ["complete blood count", "cbc", "blood count", "haemogram", "hemogram"],
    ["kidney", "renal", "kft", "rft"],
    ["liver", "hepatic", "lft"],
    ["thyroid", "tsh"],
    ["x ray", "xray", "radiograph"],
    ["ultrasound", "sonography", "usg"],
    ["medicine", "medication", "drug"],
    ["date of birth", "dob", "birth date"],
    ["phone", "mobile", "contact number"],
    ["address", "residence"],
    ["doctor", "physician", "consultant"],
]

MODELS = [
    {"id": "vocabulary", "label": "Medical vocabulary", "description": "Exact words plus medical abbreviations and synonyms (BP, sugar, Hb)."},
    {"id": "exact", "label": "Exact words", "description": "Only the words you type, nothing else."},
]
try:  # optional pretrained model
    import importlib.util
    if importlib.util.find_spec("sentence_transformers"):
        MODELS.append({"id": "semantic", "label": "Semantic (MiniLM)", "description": "Pretrained sentence model. Finds related meanings, so it may show related terms."})
except Exception:  # pragma: no cover
    pass


def available_models() -> list[dict]:
    return MODELS


def stem(w: str) -> str:
    w = w.lower()
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith("es") and w[-3] in "sxz" or w.endswith(("ches", "shes")):
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss") and not w.endswith("us"):
        return w[:-1]
    return w


def _words(text: str) -> list[str]:
    text = re.sub(r"[-/]", " ", text.lower())
    return re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", text)


def chunk_text(text: str) -> list[str]:
    """Overlapping chunks of CHUNK_WORDS words that keep the original line breaks."""
    spans = [m.span() for m in re.finditer(r"\S+", text)]
    if not spans:
        return []
    chunks, step = [], CHUNK_WORDS - OVERLAP
    for i in range(0, len(spans), step):
        last = min(i + CHUNK_WORDS, len(spans)) - 1
        chunks.append(text[spans[i][0]:spans[last][1]])
        if i + CHUNK_WORDS >= len(spans):
            break
    return chunks


def _phrase_in(tokens: list[str], phrase: list[str]) -> tuple[int, int] | None:
    n = len(phrase)
    for i in range(len(tokens) - n + 1):
        if tokens[i:i + n] == phrase:
            return i, i + n
    return None


def parse_query(question: str, mode: str) -> list[list[list[str]]]:
    """Return clauses. A clause is a list of alternatives; an alternative is a list of stems that must all be present."""
    tokens = [stem(w) for w in _words(question)]
    clauses: list[list[list[str]]] = []
    used = [False] * len(tokens)

    if mode == "vocabulary":
        for group in VOCABULARY:
            alts = [[stem(w) for w in _words(p)] for p in group]
            for alt in sorted(alts, key=len, reverse=True):
                hit = _phrase_in(tokens, alt)
                if hit and not any(used[hit[0]:hit[1]]):
                    for k in range(*hit):
                        used[k] = True
                    clauses.append(alts)
                    break

    for i, t in enumerate(tokens):
        if used[i] or t in FILLER or t in ENGLISH_STOP_WORDS or len(t) < 2:
            continue
        alts = [[t]]
        if mode == "vocabulary":
            for group in VOCABULARY:
                gstems = [[stem(w) for w in _words(p)] for p in group]
                if [t] in gstems:
                    alts = gstems
                    break
        clauses.append(alts)
    if not clauses:  # the question was only filler words: fall back to the plain words
        clauses = [[[t]] for t in tokens if t not in ENGLISH_STOP_WORDS and len(t) > 1]
    return clauses


def _positions(tokens: list[str]) -> dict[str, list[int]]:
    pos: dict[str, list[int]] = {}
    for i, t in enumerate(tokens):
        pos.setdefault(t, []).append(i)
    return pos


def _alt_hit(alt: list[str], pos: dict[str, list[int]]) -> list[int] | None:
    """Positions of the alternative if every stem is present and consecutive ones sit close together."""
    if any(s not in pos for s in alt):
        return None
    if len(alt) == 1:
        return pos[alt[0]]
    starts = []
    for p0 in pos[alt[0]]:
        cur, ok = p0, True
        for s in alt[1:]:
            nxt = [p for p in pos[s] if 0 < p - cur <= WINDOW]
            if not nxt:
                ok = False
                break
            cur = nxt[0]
        if ok:
            starts.append(p0)
    return starts or None


def _match_chunk(clauses, tokens: list[str]) -> tuple[list[str], int] | None:
    """Return (matched stems, hit count) when every clause is satisfied, else None."""
    pos = _positions(tokens)
    matched: list[str] = []
    hits = 0
    clause_starts = []
    for alts in clauses:
        found = None
        for alt in alts:
            p = _alt_hit(alt, pos)
            if p:
                found = (alt, p)
                break
        if not found:
            return None
        matched.extend(found[0])
        hits += len(found[1])
        clause_starts.append(found[1])
    # adjacent single-word clauses from the question must also be close to each other in the chunk
    for a, b in zip(clause_starts, clause_starts[1:]):
        if not any(0 < abs(y - x) <= WINDOW + 1 for x in a for y in b):
            return None
    return matched, hits


def _snippet(text: str, terms: set[str]) -> str:
    """A few whole lines around the match, one per line, so the result reads like the document."""
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    hit = [i for i, ln in enumerate(lines) if terms and any(stem(w) in terms for w in _words(ln))]
    if hit:
        keep = [max(0, hit[0] - 1)] + hit[:4]
        picked = sorted(set(keep))
    else:
        picked = list(range(min(4, len(lines))))
    return "\n".join(lines[i][:180] for i in picked[:6])


def search(db: Session, question: str, patient_id: int | None = None, top_k: int = 8,
           verified_only: bool = False, mode: str = "vocabulary", doc_type: str | None = None) -> dict:
    mode = mode if mode in {m["id"] for m in MODELS} else "vocabulary"
    q = db.query(Document).filter(Document.raw_text != "")
    if patient_id:
        q = q.filter(Document.patient_id == patient_id)
    if verified_only:
        q = q.filter(Document.status == "verified")
    if doc_type:
        q = q.filter(Document.doc_type == doc_type)
    docs = q.all()
    patients = {p.id: p for p in db.query(Patient).all()}
    base = {"model": mode, "documents_searched": len(docs), "terms": [], "results": []}
    if not docs:
        return base

    corpus = []
    for d in docs:
        p = patients.get(d.patient_id)
        for n, c in enumerate(chunk_text(d.raw_text), 1):
            corpus.append({"document_id": d.id, "filename": d.filename, "doc_type": d.doc_type, "doc_date": d.doc_date,
                           "status": d.status, "chunk_no": n, "raw": c, "tokens": [stem(w) for w in _words(c)],
                           "patient": p.full_name if p else "Unassigned", "patient_id": d.patient_id,
                           "mrn": p.mrn if p else ""})

    if mode == "semantic":
        return {**base, "results": _semantic(question, corpus, top_k)}

    clauses = parse_query(question, mode)
    if not clauses:
        return base
    base["terms"] = sorted({s for alts in clauses for alt in alts for s in alt})

    df = Counter()
    for c in corpus:
        df.update(set(c["tokens"]))
    n_chunks = len(corpus)
    best: dict[int, dict] = {}
    for c in corpus:
        m = _match_chunk(clauses, c["tokens"])
        if not m:
            continue
        matched, hits = m
        tf = Counter(c["tokens"])
        score = sum((1 + math.log(tf[s])) * (math.log((1 + n_chunks) / (1 + df[s])) + 1) for s in set(matched))
        score = score / math.sqrt(len(c["tokens"]) or 1)
        cur = best.get(c["document_id"])
        if not cur or score > cur["score"]:
            best[c["document_id"]] = {**c, "score": score, "hits": hits, "matched": sorted(set(matched))}

    ranked = sorted(best.values(), key=lambda r: r["score"], reverse=True)[:top_k]
    top = ranked[0]["score"] if ranked else 1
    results = []
    for r in ranked:
        terms = set(r["matched"])
        results.append({
            "document_id": r["document_id"], "filename": r["filename"], "doc_type": r["doc_type"], "doc_date": r["doc_date"],
            "status": r["status"], "chunk_no": r["chunk_no"], "patient": r["patient"], "patient_id": r["patient_id"], "mrn": r["mrn"],
            "text": _snippet(r["raw"], terms), "raw": r["raw"], "matched": r["matched"], "hits": r["hits"],
            "relevance": round(r["score"] / top * 100) if top else 0, "score": round(r["score"], 3)})
    return {**base, "results": results}


_ST_MODEL = None


def _semantic(question: str, corpus: list[dict], top_k: int) -> list[dict]:
    """Optional pretrained embedding model (downloaded on first use). Cut-off keeps unrelated passages out."""
    global _ST_MODEL
    try:
        from sentence_transformers import SentenceTransformer, util
        if _ST_MODEL is None:
            _ST_MODEL = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        emb = _ST_MODEL.encode([c["raw"] for c in corpus], convert_to_tensor=True)
        sims = util.cos_sim(_ST_MODEL.encode(question, convert_to_tensor=True), emb)[0].tolist()
    except Exception:
        return []
    best: dict[int, dict] = {}
    for c, s in zip(corpus, sims):
        if s >= 0.45 and (c["document_id"] not in best or s > best[c["document_id"]]["score"]):
            best[c["document_id"]] = {**c, "score": s}
    out = []
    for r in sorted(best.values(), key=lambda r: r["score"], reverse=True)[:top_k]:
        out.append({"document_id": r["document_id"], "filename": r["filename"], "doc_type": r["doc_type"], "doc_date": r["doc_date"],
                    "status": r["status"], "chunk_no": r["chunk_no"], "patient": r["patient"], "patient_id": r["patient_id"], "mrn": r["mrn"],
                    "text": _snippet(r["raw"], set()), "raw": r["raw"], "matched": [], "hits": 0, "relevance": round(r["score"] * 100), "score": round(r["score"], 3)})
    return out
