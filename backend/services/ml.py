"""MEDOCS trained models (trained by us on synthetic documents, see train/).

Three small models replace the optional Gemini calls and run fully offline:
  1. document-type classifier  : TF-IDF + logistic regression
  2. field tagger              : linear-chain CRF that labels words (name, age, DOB, doctor ...)
  3. answer model              : logistic-regression line ranker that picks the lines that answer a question

Every function degrades gracefully: when a model file is missing the caller simply keeps the rule-based result.
"""
from __future__ import annotations

import re
from pathlib import Path

MODEL_DIR = Path(__file__).resolve().parents[2] / "models"
TAGGED_FIELDS = ["full_name", "age", "gender", "dob", "blood_group", "phone", "address", "mrn", "doctor", "doc_date", "subject", "department"]
MONTHS = {"jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"}
_cache: dict = {}


# ------------------------------------------------------------------ tokenising + features (shared with train/)
_LABEL_RE = re.compile(r"^\s*([A-Za-z][A-Za-z0-9 /.\-]{0,26}?)\s*(?::|=|\.{3,}|\s-\s)\s*")


def shape(w: str) -> str:
    s = re.sub(r"[A-Z]+", "X", w)
    s = re.sub(r"[a-z]+", "x", s)
    return re.sub(r"\d+", "d", s)


def tokenize(text: str) -> list[dict]:
    """Whitespace tokens with their line, segment label and distance from the label separator."""
    tokens: list[dict] = []
    offset = 0
    for li, line in enumerate(text.split("\n")):
        # a line can hold several segments: "Patient: X | Age: 52" or "name=X; age=52"
        seg_starts = [0] + [m.end() for m in re.finditer(r"\s[|;]\s|;\s", line)]
        for si, a in enumerate(seg_starts):
            b = seg_starts[si + 1] if si + 1 < len(seg_starts) else len(line)
            seg = line[a:b]
            m = _LABEL_RE.match(seg)
            label_end = m.end() if m else 0
            label = re.sub(r"[^a-z ]", "", m.group(1).lower()).strip() if m else ""
            first = [x.lower().strip(":.,") for x in seg.split()[:2]] + ["", ""]
            since = 0
            pos = 0
            pieces = []
            for tm in re.finditer(r"\S+", seg):
                if m and tm.start() < label_end < tm.end():      # "name=Pooja": split the glued label from its value
                    pieces.append((tm.start(), label_end, tm.group()[:label_end - tm.start()]))
                    pieces.append((label_end, tm.end(), tm.group()[label_end - tm.start():]))
                else:
                    pieces.append((tm.start(), tm.end(), tm.group()))
            for ps, pe, ptxt in pieces:
                start = offset + a + ps
                in_value = bool(m) and ps >= label_end
                if in_value:
                    since += 1
                tokens.append({"text": ptxt, "start": start, "end": offset + a + pe, "line": li, "pos": pos,
                               "label": label, "in_value": in_value, "since": since, "l0": first[0], "l1": first[1]})
                pos += 1
        offset += len(line) + 1
    return tokens


def token_features(tokens: list[dict], i: int) -> dict:
    t = tokens[i]
    w = t["text"]
    lw = w.lower().strip(".,;:()[]|")
    f = {
        "bias": 1.0, "w": lw, "shape": shape(w), "p2": lw[:2], "p3": lw[:3], "s2": lw[-2:], "s3": lw[-3:],
        "title": w.istitle(), "upper": w.isupper() and len(w) > 1, "digit": w.isdigit(), "hasdigit": any(c.isdigit() for c in w),
        "len": min(len(w), 12), "lstart": t["pos"] == 0, "pos": min(t["pos"], 6), "lab": t["label"], "inval": t["in_value"],
        "since": min(t["since"], 8), "l0": t["l0"], "l1": t["l1"],
        "date": bool(re.fullmatch(r"\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}", w)), "month": lw[:3] in MONTHS and lw.isalpha() and len(lw) <= 9,
        "mrn": bool(re.fullmatch(r"[A-Za-z]{1,4}-?\d{4,}", w)), "plus": w.startswith("+"),
    }
    for off in (-3, -2, -1, 1, 2):
        j = i + off
        if 0 <= j < len(tokens) and tokens[j]["line"] == t["line"]:
            wj = tokens[j]["text"]
            f[f"{off}:w"] = wj.lower().strip(".,;:()[]|")
            if abs(off) == 1:
                f[f"{off}:shape"] = shape(wj)
        elif abs(off) == 1:
            f[f"{off}:edge"] = True
    if i > 1 and tokens[i - 2]["line"] == t["line"] == tokens[i - 1]["line"]:
        f["-2-1"] = tokens[i - 2]["text"].lower() + "_" + tokens[i - 1]["text"].lower()
    return f


# ------------------------------------------------------------------ loading
def _load(name: str):
    if name in _cache:
        return _cache[name]
    obj = None
    try:
        import joblib
        if name == "doc_type" and (MODEL_DIR / "doc_type.joblib").exists():
            obj = joblib.load(MODEL_DIR / "doc_type.joblib")
        elif name == "answer" and (MODEL_DIR / "answer_ranker.joblib").exists():
            obj = joblib.load(MODEL_DIR / "answer_ranker.joblib")
        elif name == "tagger" and (MODEL_DIR / "field_tagger.crfsuite").exists():
            import sklearn_crfsuite
            obj = sklearn_crfsuite.CRF(model_filename=str(MODEL_DIR / "field_tagger.crfsuite"))
    except Exception:
        obj = None
    _cache[name] = obj
    return obj


def status() -> dict:
    import json
    rep = {}
    try:
        rep = json.loads((MODEL_DIR / "report.json").read_text())
    except Exception:
        pass
    return {"doc_type": _load("doc_type") is not None, "tagger": _load("tagger") is not None, "answer": _load("answer") is not None,
            "trained_on": rep.get("trained_on")}


# ------------------------------------------------------------------ 1. document type
def classify_type(text: str) -> tuple[str, float] | None:
    m = _load("doc_type")
    if m is None or not text.strip():
        return None
    proba = m.predict_proba([text[:6000]])[0]
    k = int(proba.argmax())
    return str(m.classes_[k]), float(proba[k])


# ------------------------------------------------------------------ 2. field tagger
def tag_fields(text: str) -> dict[str, tuple[str, float]]:
    """field -> (raw text, confidence) for the best span of each field."""
    crf = _load("tagger")
    if crf is None or not text.strip():
        return {}
    tokens = tokenize(text)
    if not tokens:
        return {}
    feats = [token_features(tokens, i) for i in range(len(tokens))]
    tags = crf.predict_single(feats)
    marg = crf.predict_marginals_single(feats)
    spans: dict[str, list] = {}
    i = 0
    while i < len(tags):
        if tags[i] != "O":
            fld = tags[i][2:]
            j = i
            probs = [marg[i].get(tags[i], 0.0)]
            while j + 1 < len(tags) and tags[j + 1] == f"I-{fld}":
                j += 1
                probs.append(marg[j].get(tags[j], 0.0))
            raw = text[tokens[i]["start"]:tokens[j]["end"]].strip(" ,;:|")
            spans.setdefault(fld, []).append((sum(probs) / len(probs), raw))
            i = j + 1
        else:
            i += 1
    return {f: (max(v)[1], round(max(v)[0], 2)) for f, v in spans.items()}


# ------------------------------------------------------------------ merge into the extractor result
def _norm(field: str, raw: str):
    from . import extractor
    raw = raw.strip()
    if field in ("dob", "doc_date"):
        return extractor.normalize_date(raw) or None
    if field == "age":
        m = re.search(r"\d{1,3}", raw)
        return int(m.group()) if m and 0 <= int(m.group()) <= 120 else None
    if field == "gender":
        g = raw.strip(".").lower()
        return {"m": "Male", "male": "Male", "f": "Female", "female": "Female"}.get(g) or (raw.title() if g in ("other",) else None)
    if field == "blood_group":
        m = re.match(r"(?i)^(AB|A|B|O)\s*(\+|-|pos(?:itive)?|neg(?:ative)?|\+ve|-ve)?$", raw)
        if not m:
            return None
        s = (m.group(2) or "").lower()
        return m.group(1).upper() + ("+" if s.startswith(("+", "pos")) else "-" if s else "")
    if field == "full_name":
        return extractor._clean_name(raw) or None
    if field == "mrn":
        return raw.upper()
    return raw or None


def enhance(text: str, fields: dict) -> None:
    """Fill or correct `fields` (mutated) with the trained models. Rules stay when they are confident."""
    ct = classify_type(text)
    if ct:
        label, p = ct
        cur = fields.get("doc_type", {})
        if p >= 0.75 or (p >= 0.5 and cur.get("confidence", 0) < 0.8):
            fields["doc_type"] = {"value": label, "confidence": round(p, 2)}
    for fld, (raw, conf) in tag_fields(text).items():
        if fld not in TAGGED_FIELDS or conf < 0.5:
            continue
        val = _norm(fld, raw)
        if val in (None, ""):
            continue
        cur = fields.get(fld)
        if cur is None or (cur["confidence"] < 0.7 and conf > cur["confidence"]):
            fields[fld] = {"value": val, "confidence": round(min(conf, 0.95), 2)}


# ------------------------------------------------------------------ 3. answer model
def _qtokens(q: str) -> list[str]:
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
    return [w for w in re.findall(r"[a-z0-9]+", q.lower()) if w not in ENGLISH_STOP_WORDS and len(w) > 1]


def pair_features(question: str, line: str, idx: int, n: int, doc_type: str) -> dict:
    qt = _qtokens(question)
    lt = re.findall(r"[a-z0-9]+", line.lower())
    lset = set(lt)
    label = line.split(":")[0].lower() if ":" in line else ""
    f: dict = {"bias": 1.0, "n_overlap": float(sum(1 for w in qt if w in lset)), "frac_overlap": sum(1 for w in qt if w in lset) / (len(qt) or 1),
               "has_num": float(any(c.isdigit() for c in line)), "has_colon": float(":" in line), "rel_pos": idx / max(n - 1, 1),
               "short": float(len(lt) <= 12), "has_unit": float(bool(re.search(r"\b(mg|dl|ml|mmhg|g/dl|kg|cm|/min|%|inr)\b", line.lower())))}
    for q in qt[:6]:
        f[f"dt|{doc_type}|{q}"] = 1.0
        for w in lt[:14]:
            f[f"x|{q}|{w}"] = 1.0
        if label:
            f[f"lab|{q}|{label.strip()[:24]}"] = 1.0
    return f


def rank_lines(question: str, lines: list[str], doc_type: str) -> list[float]:
    m = _load("answer")
    if m is None or not lines:
        return []
    X = m["hasher"].transform([pair_features(question, ln, i, len(lines), doc_type) for i, ln in enumerate(lines)])
    return [float(p) for p in m["lr"].predict_proba(X)[:, 1]]


def compose_answer(question: str, results: list[dict], max_docs: int = 4) -> tuple[str | None, list[dict]]:
    """Pick the answering lines from the retrieved passages. Returns (short summary, structured items)."""
    items: list[dict] = []
    for n, r in enumerate(results[:max_docs], 1):
        lines = [ln.strip() for ln in r.get("raw", "").split("\n") if ln.strip()]
        probs = rank_lines(question, lines, r.get("doc_type", ""))
        if not probs:
            return None, []
        order = sorted(range(len(lines)), key=lambda i: probs[i], reverse=True)
        keep = [i for i in order[:3] if probs[i] >= 0.5]
        for i in sorted(keep):
            label, value = (lines[i].split(":", 1) + [""])[:2] if ":" in lines[i] else ("", lines[i])
            items.append({"source": n, "patient": r["patient"], "mrn": r.get("mrn", ""), "doc_type": r["doc_type"], "doc_date": r["doc_date"],
                          "label": label.strip(), "value": value.strip(), "confidence": round(probs[i], 2), "document_id": r["document_id"]})
    if not items:
        return None, []
    head = items[0]
    more = f" and {len(items) - 1} more line{'s' if len(items) > 2 else ''}" if len(items) > 1 else ""
    summary = f"{head['patient']}: {head['label'] + ' - ' if head['label'] else ''}{head['value']} [Source {head['source']}]{more}"
    return summary, items
