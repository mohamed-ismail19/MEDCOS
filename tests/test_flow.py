"""End-to-end test of MEDOCS: roles, OCR auto-fill, verification workflow, timeline, RAG, audit log.
Run:  python -m tests.test_flow
Uses a throw-away SQLite database - your real medocs.db is untouched.
"""
import os
import sys
import tempfile
from pathlib import Path

tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{tmp}/test.db"
os.environ["GEMINI_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from backend.main import app  # noqa: E402
from scripts.seed import main as seed  # noqa: E402

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
passed = 0


def check(cond, label):
    global passed
    print(("  PASS  " if cond else "  FAIL  ") + label)
    if not cond:
        sys.exit(1)
    passed += 1


def login(c, user, pw, portal):
    r = c.post("/api/auth/login", json={"username": user, "password": pw, "portal": portal})
    return r, {"Authorization": f"Bearer {r.json().get('token', '')}"}


seed()
c = TestClient(app)

print("Authentication & role separation")
r, admin = login(c, "admin", "Admin@123", "admin")
check(r.status_code == 200, "admin signs in via admin portal")
r, doctor = login(c, "dr.meera", "Doctor@123", "doctor")
check(r.status_code == 200, "doctor signs in via doctor portal")
r, staff = login(c, "nurse.priya", "Staff@123", "staff")
check(r.status_code == 200, "staff signs in via staff portal")
check(login(c, "dr.meera", "Doctor@123", "admin")[0].status_code == 403, "doctor is refused on the admin login page")
check(login(c, "nurse.priya", "Staff@123", "doctor")[0].status_code == 403, "staff is refused on the doctor login page")
check(login(c, "admin", "wrong", "admin")[0].status_code == 401, "wrong password rejected")
check(c.get("/api/patients").status_code == 401, "API requires a token")

print("Permissions")
check(c.get("/api/admin/users", headers=doctor).status_code == 403, "doctor cannot open admin API")
check(c.get("/api/admin/users", headers=staff).status_code == 403, "staff cannot open admin API")
check(c.get("/api/patients", headers=admin).status_code == 403, "admin cannot read patient records")
check(c.get("/api/documents", headers=admin).status_code == 403, "admin cannot read documents")
check(c.get("/api/patients", headers=staff).status_code == 200, "staff can list patients")

base = c.get("/api/admin/stats", headers=admin).json()

print("Upload + OCR auto-fill")
pdf = (SAMPLES / "lab_report_ananya.pdf").read_bytes()
r = c.post("/api/documents/upload", headers=doctor, files={"file": ("x.pdf", pdf)})
check(r.status_code == 403, "doctor cannot upload (staff task)")
r = c.post("/api/documents/upload", headers=staff, files={"file": ("lab_report_ananya.pdf", pdf)})
check(r.status_code == 201, "staff uploads a PDF")
d1 = r.json()
ex = d1["extracted"]
check(ex["full_name"]["value"] == "Ananya Sharma", "name auto-filled")
check(ex["age"]["value"] == 34 and ex["gender"]["value"] == "Female", "age and gender auto-filled")
check(ex["dob"]["value"] == "1992-03-14", "date of birth normalised to ISO")
check(d1["doc_type"] == "Lab Report" and d1["doc_date"] == "2026-11-18", "document type and date detected")
check(d1["suggested_patient"] and d1["suggested_patient"]["mrn"] == "MD-000001", "existing patient suggested by MRN")

img = (SAMPLES / "consultation_scan_rahul.png").read_bytes()
r = c.post("/api/documents/upload", headers=staff, files={"file": ("scan.png", img)})
d2 = r.json()
check(d2["ocr_used"] is True, "scanned image goes through OCR")
check(d2["extracted"].get("full_name", {}).get("value") == "Rahul Verma", "OCR reads the patient name from the scan")
check(d2["extracted"].get("gender", {}).get("value") == "Male", "OCR reads gender from the scan")
check(d2["doc_type"] == "Consultation Note", "OCR scan classified as consultation note")

docx = (SAMPLES / "prescription_meena.docx").read_bytes()
r = c.post("/api/documents/upload", headers=staff, files={"file": ("rx.docx", docx)})
d3 = r.json()
check(d3["extracted"]["full_name"]["value"] == "Meena Iyer", "DOCX parsed")
check(d3["suggested_patient"] and d3["suggested_patient"]["mrn"] == "MD-000003", "existing patient matched by name for a DOCX")
newtxt = b"Laboratory report\nPatient Name: Suresh Kumar\nAge: 45\nGender: Male\nSubject: Complete Blood Count\nReport Date: 10/12/2026"
r = c.post("/api/documents/upload", headers=staff, files={"file": ("new.txt", newtxt)})
d4 = r.json()
check(r.status_code == 201 and d4["suggested_patient"] is None, "unknown patient is not wrongly matched")
check(c.post("/api/documents/upload", headers=staff, files={"file": ("a.exe", b"MZ")}).status_code == 400, "unsupported file type refused")

print("Review -> submit -> verify workflow")
r = c.post(f"/api/documents/{d1['id']}/submit", headers=staff)
check(r.status_code == 400, "cannot submit while not linked to a patient")
r = c.patch(f"/api/documents/{d1['id']}", headers=staff, json={"fields": {"age": "34"}, "patient_id": d1["suggested_patient"]["id"]})
check(r.status_code == 200 and r.json()["patient_id"] == d1["suggested_patient"]["id"], "staff links document to patient")
check(c.post(f"/api/documents/{d1['id']}/verify", headers=doctor, json={"approve": True}).status_code == 409, "doctor cannot verify before submission")
check(c.post(f"/api/documents/{d1['id']}/submit", headers=staff).status_code == 200, "staff submits for verification")
check(c.patch(f"/api/documents/{d1['id']}", headers=staff, json={"fields": {}}).status_code == 409, "staff cannot edit after submitting")
check(c.post(f"/api/documents/{d1['id']}/verify", headers=staff, json={"approve": True}).status_code == 403, "staff cannot verify")
check(c.post(f"/api/documents/{d1['id']}/verify", headers=doctor, json={"approve": False}).status_code == 400, "sending back needs a note")
r = c.post(f"/api/documents/{d1['id']}/verify", headers=doctor, json={"approve": False, "note": "Please recheck blood group"})
check(r.json()["status"] == "rejected", "doctor sends document back")
check(c.patch(f"/api/documents/{d1['id']}", headers=staff, json={"fields": {"blood_group": "B+"}}).status_code == 200, "staff can fix a rejected document")
c.post(f"/api/documents/{d1['id']}/submit", headers=staff)
r = c.post(f"/api/documents/{d1['id']}/verify", headers=doctor, json={"approve": True, "note": "Looks correct"})
check(r.json()["status"] == "verified", "doctor verifies the document")

# new patient created from a document
r = c.patch(f"/api/documents/{d4['id']}", headers=staff, json={"fields": {}, "create_patient": True})
check(r.status_code == 200 and r.json()["patient_id"], "new patient profile created from document details")
c.post(f"/api/documents/{d4['id']}/submit", headers=staff)

print("Timeline, conflicts and RAG")
pid = d1["suggested_patient"]["id"]
tl = c.get(f"/api/patients/{pid}/timeline", headers=doctor).json()["events"]
check(any(e["type"] == "Lab Report" and e["date"] == "2026-11-18" for e in tl), "verified document appears on the timeline at its document date")
check([e["date"] for e in tl] == sorted((e["date"] for e in tl), reverse=True), "timeline is in date order (newest first)")

# conflicting document: same MRN but different age
conflict_txt = b"Patient Name: Ananya Sharma\nAge: 61\nGender: Female\nMRN: MD-000001\nReport Date: 01/12/2026\nLab report"
r = c.post("/api/documents/upload", headers=staff, files={"file": ("c.txt", conflict_txt)}, data={"patient_id": str(pid)})
check(any("age" in f and "Conflict" in f for f in r.json()["flags"]), "conflicting age against patient record is flagged for human verification")

r = c.post("/api/rag/search", headers=doctor, json={"question": "haemoglobin value", "patient_id": pid}).json()
check(r["sources"] and "Haemoglobin" in r["sources"][0]["text"], "RAG finds the passage with source reference")
check(r["sources"][0]["filename"] and r["disclaimer"], "RAG result links to its source document + disclaimer")
check(c.post("/api/rag/search", headers=admin, json={"question": "haemoglobin"}).status_code == 403, "admin cannot use record search")

# strict search: only passages that contain the words are returned, never merely "similar" ones
def rag(q, **kw):
    return c.post("/api/rag/search", headers=doctor, json={"question": q, **kw}).json()
check(rag("blood pressure readings")["sources"] == [] or all("pressure" in x["text"].lower() or "bp" in x["text"].lower() for x in rag("blood pressure readings")["sources"]),
      "'blood pressure' never returns passages that only contain 'blood'")
check(rag("zzzfoo unknownword")["sources"] == [], "a term that is not in any record returns no results")
check(rag("haemoglobin")["sources"] and rag("hb")["sources"], "medical vocabulary: 'hb' finds haemoglobin")
check(rag("hb", mode="exact")["sources"] == [], "exact model does not expand abbreviations")
check(all(x["matched"] for x in rag("haemoglobin")["sources"]), "every result lists the words that matched")
check({m["id"] for m in c.get("/api/rag/models", headers=doctor).json()} >= {"vocabulary", "exact"}, "search models are listed")


print("Built-in demo data")
pts = c.get("/api/patients", headers=staff).json()
check(len([p for p in pts if p["mrn"].startswith("MD-0000")]) >= 8, "eight demo patients are present")
allv = c.get("/api/documents?limit=300", headers=staff).json()
check(len([d for d in allv if d["filename"].startswith(("consultation", "lab_report", "radiology", "prescription", "insurance", "admission", "discharge"))]) >= 19, "demo documents are built in")
states = {d["status"] for d in allv}
check({"pending", "submitted", "verified", "rejected"} <= states, "demo documents cover every workflow state")
rej = [d for d in c.get("/api/documents?status=rejected", headers=staff).json() if d["patient_name"] == "Rahul Verma"]
check(rej and rej[0]["verifier_note"], "a demo document was sent back with a doctor's note")
rid = rej[0]["id"]
r = c.patch(f"/api/documents/{rid}", headers=staff, json={"fields": {"age": "52"}})
check(r.status_code == 200 and not any("Conflict" in f for f in r.json()["flags"]), "staff correction clears the conflict flag")
c.post(f"/api/documents/{rid}/submit", headers=staff)
check(c.post(f"/api/documents/{rid}/verify", headers=doctor, json={"approve": True}).json()["status"] == "verified", "corrected demo document is verified")

print("Dashboards, timeline and search")
sm = c.get("/api/insights/summary", headers=doctor).json()
check(len(sm["daily"]) == 30 and sm["by_type"] and sm["totals"]["verified"] >= 10, "doctor dashboard summary")
check(sm["turnaround_hours"] is not None, "average turnaround is computed")
check(c.get("/api/insights/summary", headers=admin).status_code == 403, "admin cannot read the clinical dashboard")
feed = c.get("/api/timeline", headers=doctor).json()
check(any(e["upcoming"] for e in feed["events"]) and feed["awaiting"], "global timeline has upcoming items and awaiting documents")
one = c.get(f"/api/timeline?patient_id={pid}", headers=staff).json()
check(one["events"] and all(e["patient_id"] == pid for e in one["events"]), "timeline can be filtered to one patient")
check(any(e["department"] for e in one["events"] if e["document_id"]), "document events carry department and doctor")
r = c.post(f"/api/patients/{pid}/events", headers=staff, json={"date": "2027-01-05", "type": "Appointment", "title": "Review visit", "detail": "Bring reports"})
check(r.status_code == 201, "staff add a timeline entry")
eid = r.json()["id"]
check(c.post(f"/api/patients/{pid}/events", headers=staff, json={"date": "2027-01-05", "type": "Diagnosis", "title": "x1"}).status_code == 400, "invalid entry type refused")
check(c.post(f"/api/patients/{pid}/events", headers=staff, json={"date": "05-01-2027", "type": "Note", "title": "bad date"}).status_code == 400, "invalid date refused")
check(c.delete(f"/api/patients/{pid}/events/{eid}", headers=staff).status_code == 403, "staff cannot remove entries")
check(c.delete(f"/api/patients/{pid}/events/{eid}", headers=doctor).status_code == 200, "doctor removes a manual entry")
doc_ev = next(e for e in one["events"] if e["document_id"])
check(c.delete(f"/api/patients/{pid}/events/{doc_ev['id']}", headers=doctor).status_code == 400, "document events cannot be removed")
check(all("ananya" in (d["patient_name"] or "").lower() for d in c.get("/api/documents?q=ananya", headers=doctor).json()), "document search by patient name")
check(all(d["doc_type"] == "Lab Report" for d in c.get("/api/documents?doc_type=Lab Report", headers=doctor).json()), "document filter by type")
check(c.get("/api/documents?mine=true", headers=staff).json(), "staff can list their own documents")

print("Account")
check(any(a["action"] == "login" for a in c.get("/api/auth/activity", headers=staff).json()), "my activity lists sign-ins")
r, kav = login(c, "nurse.kavin", "Staff@123", "staff")
check(c.post("/api/auth/change-password", headers=kav, json={"current_password": "wrong", "new_password": "NewPass@123"}).status_code == 400, "wrong current password refused")
check(c.post("/api/auth/change-password", headers=kav, json={"current_password": "Staff@123", "new_password": "short"}).status_code == 422, "weak new password refused")
check(c.post("/api/auth/change-password", headers=kav, json={"current_password": "Staff@123", "new_password": "NewPass@123"}).status_code == 200, "password changed")
check(login(c, "nurse.kavin", "NewPass@123", "staff")[0].status_code == 200 and login(c, "nurse.kavin", "Staff@123", "staff")[0].status_code == 401, "new password works, old one does not")

print("Admin")
r = c.post("/api/admin/users", headers=admin, json={"username": "nurse.new", "full_name": "New Nurse", "role": "staff", "department": "ICU", "password": "Welcome@123"})
check(r.status_code == 201, "admin creates a user")
uid = r.json()["id"]
check(login(c, "nurse.new", "Welcome@123", "staff")[0].status_code == 200, "new user can sign in")
c.patch(f"/api/admin/users/{uid}", headers=admin, json={"is_active": False})
check(login(c, "nurse.new", "Welcome@123", "staff")[0].status_code == 403, "deactivated user cannot sign in")
stats = c.get("/api/admin/stats", headers=admin).json()
check(stats["documents"]["verified"] == base["documents"]["verified"] + 2 and stats["patients"] == base["patients"] + 1, "statistics are correct")
logs = c.get("/api/admin/logs?limit=500", headers=admin).json()
actions = {l["action"] for l in logs}
check({"login", "login_failed", "document_uploaded", "document_verified", "rag_search"} <= actions, "activity log records sign-ins, uploads, verification and searches")

print("Frontend pages served")
for page in ["/", "/admin-login.html", "/doctor-login.html", "/staff-login.html", "/admin.html", "/doctor.html", "/staff.html", "/css/style.css", "/js/common.js", "/js/charts.js", "/js/timeline.js", "/js/views.js"]:
    check(c.get(page).status_code == 200, f"GET {page}")

rp = c.get("/api/admin/reports", headers=admin).json()
check(len(rp["daily"]) == 30 and rp["staff"] and rp["doctors"], "admin team-performance report")
check("patient" not in str(rp).lower(), "admin report contains no patient information")
sysinfo = c.get("/api/admin/system", headers=admin).json()
check(sysinfo["database"] == "sqlite" and sysinfo["stored_files"] >= 19, "admin system status")

print("Trained models (doc-type classifier, field tagger, answer model)")
from backend.services import ml, extractor
st = sysinfo.get("trained_models", {})
check(st.get("doc_type") and st.get("tagger") and st.get("answer"), "all three trained models are loaded")
packed = ("CITY CARE HOSPITAL - LAB TEST REPORT\nname=Rekha Nair; age=47; sex=Female; dob=12/03/1979;\nbg=O+; id=MD-123456; dr=Dr Arun Menon; dt=14-11-2026\n\n"
          "Haemoglobin: 12.1 g/dL (Reference 12.0 - 15.5)\n")
fl, _, dd = extractor.extract_fields(packed)
check(fl["full_name"]["value"] == "Rekha Nair" and fl["age"]["value"] == 47 and fl["gender"]["value"] == "Female", "tagger reads a format the rules cannot (key=value)")
check(fl["doc_type"]["value"] == "Lab Report" and dd == "2026-11-14", "classifier + tagger give doc type and date")
rr = c.post("/api/rag/search", headers=doctor, json={"question": "blood pressure readings"}).json()
check(rr["answer_items"] and rr["answered_by"].startswith("MEDOCS") and any("BP" in i["value"] or "Pulse" in i["value"] for i in rr["answer_items"]), "answer model returns structured lines with confidence")
check(all("raw" not in x for x in rr["sources"]), "raw chunk text is not sent to the browser")
nr = c.post("/api/rag/search", headers=doctor, json={"question": "zzzfoo"}).json()
check(not nr["answer_items"], "answer model stays silent when nothing matches")

print(f"\nAll {passed} checks passed.")
