"""Rule-based extraction of administrative fields from OCR / document text.

Produces {field: {"value": ..., "confidence": 0-1}} plus human-review flags
(missing or conflicting fields). No clinical interpretation is made.
"""
import re
from datetime import date, datetime

FIELDS = ["full_name", "age", "gender", "dob", "blood_group", "phone",
          "address", "mrn", "doctor", "subject", "department", "doc_type", "doc_date"]

DOC_TYPES = [
    ("Lab Report", r"lab(oratory)?\s+report|haematolog|hematolog|biochem|pathology|test\s+results?|cbc"),
    ("Prescription", r"prescription|\brx\b|tablets?|capsules?|\btab\.|\bsyrup"),
    ("Discharge Summary", r"discharge\s+summary|date\s+of\s+discharge"),
    ("Radiology Report", r"radiology|x-?ray|\bmri\b|ct\s+scan|ultrasound|sonography"),
    ("Consultation Note", r"consultation|clinic\s+note|opd\s+note|progress\s+note"),
    ("Admission Form", r"admission\s+form|date\s+of\s+admission|registration\s+form"),
    ("Insurance / Billing", r"insurance|invoice|bill\s+no|claim"),
]

_DATE_PATTERNS = [
    (r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b", "ymd"),
    (r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})\b", "dmy"),
    (r"\b(\d{1,2})\s*(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})[,\s]+(\d{4})\b", "d_mon_y"),
    (r"\b([A-Za-z]{3,9})\s+(\d{1,2})(?:st|nd|rd|th)?[,\s]+(\d{4})\b", "mon_d_y"),
]
_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def normalize_date(text: str) -> str:
    """Return ISO yyyy-mm-dd for the first date found in text, else ''."""
    for pattern, kind in _DATE_PATTERNS:
        m = re.search(pattern, text)
        if not m:
            continue
        try:
            a, b, c = m.groups()
            if kind == "ymd":
                y, mo, d = int(a), int(b), int(c)
            elif kind == "dmy":
                d, mo, y = int(a), int(b), int(c)  # Indian / UK convention
            elif kind == "d_mon_y":
                d, mo, y = int(a), _MONTHS[b[:3].lower()], int(c)
            else:
                mo, d, y = _MONTHS[a[:3].lower()], int(b), int(c)
            return date(y, mo, d).isoformat()
        except (ValueError, KeyError):
            continue
    return ""


def _label_value(text: str, labels: list[str], max_len: int = 80) -> str:
    """Find 'Label : value' on one line. Returns the value (trimmed) or ''."""
    for label in labels:
        m = re.search(rf"(?im)^[ \t\-•*]*{label}\s*[:\-–]\s*(.+?)\s*$", text)
        if m:
            val = m.group(1).strip()
            # cut off if another label follows on the same line (e.g. "Name: X   Age: 30")
            val = re.split(r"\s{2,}|\s+\|\s+|\s+(?:Age|Sex|Gender|DOB|Date|Phone|Mobile|MRN|UHID)\b\s*[:/]", val)[0]
            return val.strip(" ,;")[:max_len]
    return ""


def _clean_name(name: str) -> str:
    name = re.sub(r"^(mr|mrs|ms|miss|master|baby|smt|shri|dr)\.?\s+", "", name.strip(), flags=re.I)
    name = re.sub(r"[^A-Za-z .'\-]", "", name).strip()
    return " ".join(w.capitalize() if w.isupper() or w.islower() else w for w in name.split())


def _age_from_dob(dob_iso: str, ref: date | None = None) -> int | None:
    try:
        d = datetime.strptime(dob_iso, "%Y-%m-%d").date()
    except ValueError:
        return None
    ref = ref or date.today()
    return ref.year - d.year - ((ref.month, ref.day) < (d.month, d.day))


def extract_fields(text: str) -> tuple[dict, list[str], str]:
    """Return (fields, flags, doc_date_iso)."""
    fields: dict[str, dict] = {}
    flags: list[str] = []
    t = text or ""

    def put(key: str, value, conf: float):
        if value not in ("", None):
            fields[key] = {"value": value, "confidence": round(conf, 2)}

    # --- name ---
    name = _label_value(t, [r"patient\s+name", r"name\s+of\s+(?:the\s+)?patient", r"name", r"pt\.?\s*name"])
    if name:
        put("full_name", _clean_name(name), 0.9)
    all_names = {_clean_name(m.group(1)).lower() for m in re.finditer(
        r"(?im)^[ \t]*(?:patient\s+name|name\s+of\s+patient)\s*[:\-–]\s*(.+?)\s*$", t)}
    if len(all_names) > 1:
        flags.append("Conflict: more than one patient name found in the document")

    # --- age / gender (also handles '34 Y / F' and 'Age/Sex: 34/Female') ---
    age = None
    m = re.search(r"(?i)\bage\s*[:\-–]?\s*(\d{1,3})\b", t)
    if m:
        age = int(m.group(1))
    if age is None:
        m = re.search(r"(?i)\b(\d{1,3})\s*(?:yrs?|years?)(?:\s*old)?\b", t)
        if m:
            age = int(m.group(1))
    if age is None:
        m = re.search(r"(?i)age\s*/\s*(?:sex|gender)\s*[:\-–]?\s*(\d{1,3})", t)
        if m:
            age = int(m.group(1))
    if age is not None and 0 <= age <= 120:
        put("age", age, 0.85)

    g = _label_value(t, [r"gender", r"sex"])
    if not g:
        m = re.search(r"(?i)age\s*/\s*(?:sex|gender)\s*[:\-–]?\s*\d{1,3}\s*[/,\s]\s*(male|female|m|f|other)", t)
        g = m.group(1) if m else ""
    if not g:
        m = re.search(r"(?i)\b(?:\d{1,3})\s*(?:y|yrs?|years?)\s*[/,]\s*(male|female|m|f)\b", t)
        g = m.group(1) if m else ""
    if not g:  # inline form, e.g. "Age: 52 Years   Sex: Male"
        m = re.search(r"(?i)\b(?:sex|gender)\s*[:\-–]\s*(male|female|other|m|f)\b", t)
        g = m.group(1) if m else ""
    if g:
        gl = g.strip().lower()
        gender = {"m": "Male", "male": "Male", "f": "Female", "female": "Female"}.get(gl, g.strip().capitalize())
        put("gender", gender, 0.85)

    # --- dob ---
    dob_raw = _label_value(t, [r"date\s+of\s+birth", r"d\.?o\.?b\.?", r"birth\s+date"], max_len=40)
    dob = normalize_date(dob_raw) if dob_raw else ""
    if dob:
        put("dob", dob, 0.9)
        calc = _age_from_dob(dob)
        if "age" in fields and calc is not None and abs(calc - fields["age"]["value"]) > 1:
            flags.append(f"Conflict: stated age {fields['age']['value']} does not match date of birth (calculated {calc})")
        if "age" not in fields and calc is not None and 0 <= calc <= 120:
            put("age", calc, 0.6)

    # --- blood group ---
    m = re.search(r"(?i)blood\s*(?:group|type)?\s*[:\-–]?\s*(AB|A|B|O)(?![A-Za-z])\s*([+\-]|positive|negative|pos|neg|ve)?", t)
    if m:
        sign = (m.group(2) or "").lower()
        sign = "+" if sign in ("+", "positive", "pos") else "-" if sign else ""
        put("blood_group", m.group(1).upper() + sign, 0.85 if sign else 0.5)

    # --- phone ---
    m = re.search(r"(?i)(?:phone|mobile|mob|contact|tel)[^\d+]{0,15}(\+?\d[\d\s\-]{8,15}\d)", t)
    if m:
        put("phone", re.sub(r"\s+", " ", m.group(1)).strip(), 0.8)

    # --- address ---
    addr = _label_value(t, [r"address", r"residence"], max_len=200)
    if addr:
        put("address", addr, 0.7)

    # --- MRN / UHID ---
    m = re.search(r"(?i)\b(?:mrn|uhid|ip\s*no|op\s*no|patient\s*id|reg(?:istration)?\.?\s*no)\s*[:#\-–]?\s*([A-Za-z0-9\-/]{3,25})", t)
    if m:
        put("mrn", m.group(1).strip().upper(), 0.85)

    # --- treating doctor ---
    doc = _label_value(t, [r"(?:referred\s+by|consultant|doctor|physician|treating\s+doctor|consulting\s+doctor)"], 60)
    if not doc:
        m = re.search(r"(?m)\bDr\.?\s+([A-Z][A-Za-z.\- ]{2,40})", t)
        doc = m.group(0) if m else ""
    if doc:
        put("doctor", doc.strip(), 0.7)

    # --- subject (test / procedure / reason for visit) and department ---
    subj = _label_value(t, [r"subject", r"test\s+name", r"panel", r"procedure", r"study", r"examination",
                            r"reason\s+for\s+visit"], 100)
    if subj:
        put("subject", subj, 0.75)
    dept = _label_value(t, [r"department", r"specialty", r"speciality", r"unit", r"ward"], 60)
    if dept:
        put("department", dept, 0.75)

    # --- doc type ---
    doc_type, best = "Other", 0
    low = t.lower()
    heading = low[:300]  # the title of a document is the strongest hint of its type
    for label, pattern in DOC_TYPES:
        hits = len(re.findall(pattern, low)) + 2 * len(re.findall(pattern, heading))
        if hits > best:
            doc_type, best = label, hits
    put("doc_type", doc_type, 0.8 if best >= 2 else 0.55 if best == 1 else 0.3)

    # --- document date ---
    doc_date = ""
    raw = _label_value(t, [r"report\s+date", r"date\s+of\s+(?:report|consultation|visit|admission|discharge|issue)",
                           r"visit\s+date", r"collected\s+on", r"date"], max_len=40)
    if raw:
        doc_date = normalize_date(raw)
    guessed = False
    if not doc_date:
        guessed = True
        for m in re.finditer(r"[^\n]{0,40}\d{4}[^\n]{0,20}|[^\n]{0,20}\d{1,2}[-/.]\d{1,2}[-/.]\d{4}", t):
            candidate = normalize_date(m.group(0))
            if candidate and candidate != fields.get("dob", {}).get("value"):
                doc_date = candidate
                break
    if doc_date:
        put("doc_date", doc_date, 0.5 if guessed else 0.75)

    # --- trained models (field tagger + document-type classifier): fill gaps and correct weak rule results ---
    try:
        from . import ml
        before = {k: v["value"] for k, v in fields.items()}
        ml.enhance(t, fields)
        if fields.get("doc_date"):
            doc_date = fields["doc_date"]["value"]
        for k, v in fields.items():
            if before.get(k) != v["value"] and k not in ("doc_type",):
                v["source"] = "model"
        if "age" in fields and "dob" in fields:
            calc = _age_from_dob(fields["dob"]["value"])
            msg = f"Conflict: stated age {fields['age']['value']} does not match date of birth (calculated {calc})"
            if calc is not None and abs(calc - fields["age"]["value"]) > 1 and not any(f.startswith("Conflict: stated age") for f in flags):
                flags.append(msg)
    except Exception:
        pass

    # --- missing-field flags (for human verification) ---
    for key, label in [("full_name", "patient name"), ("age", "age"), ("gender", "gender"),
                       ("doc_date", "document date")]:
        if key not in fields:
            flags.append(f"Missing: {label} could not be read - please fill in manually")
    low_conf = [k for k, v in fields.items() if v["confidence"] < 0.6 and k != "doc_type"]
    for k in low_conf:
        flags.append(f"Check: low confidence for {k.replace('_', ' ')}")

    return fields, flags, doc_date


def compare_with_patient(fields: dict, patient) -> list[str]:
    """Flag conflicts between extracted fields and the saved patient profile."""
    flags = []
    if not patient:
        return flags
    n = fields.get("full_name", {}).get("value")
    if n and patient.full_name and n.strip().lower() != patient.full_name.strip().lower():
        flags.append(f"Conflict: name on document ('{n}') differs from patient record ('{patient.full_name}')")
    a = fields.get("age", {}).get("value")
    if a is not None and patient.age is not None and abs(int(a) - int(patient.age)) > 1:
        flags.append(f"Conflict: age on document ({a}) differs from patient record ({patient.age})")
    g = fields.get("gender", {}).get("value")
    if g and patient.gender and g.lower() != patient.gender.lower():
        flags.append(f"Conflict: gender on document ({g}) differs from patient record ({patient.gender})")
    b = fields.get("blood_group", {}).get("value")
    if b and patient.blood_group and b != patient.blood_group:
        flags.append(f"Conflict: blood group on document ({b}) differs from patient record ({patient.blood_group})")
    return flags
