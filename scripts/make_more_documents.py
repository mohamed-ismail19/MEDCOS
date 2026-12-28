"""Generate the separate pack of 10 extra synthetic documents for future demos.

    python -m scripts.make_more_documents      ->  more_documents/ (10 files + INDEX.md)

Upload them as the nurse/staff user ("Upload & auto-fill") to show OCR, conflict flags and new-patient creation.
"""
from datetime import date
from pathlib import Path

from . import doc_factory as fx
from .demo_data import DEMO_PATIENTS, MEERA, ARJUN

OUT = Path(__file__).resolve().parent.parent / "more_documents"
BY_MRN = {p["mrn"]: p for p in DEMO_PATIENTS}

NEW_PATIENTS = {
    "MD-000009": dict(mrn="MD-000009", full_name="Suresh Kumar", gender="Male", dob="1981-02-10", blood_group="B+",
                      phone="+91 98410 22334", address="19, Nehru Street, Erode"),
    "MD-000010": dict(mrn="MD-000010", full_name="Divya Menon", gender="Female", dob="1996-07-23", blood_group="A+",
                      phone="+91 90950 66778", address="5, Beach Road, Kochi"),
}

# (file name, mrn, spec, date, options, what to look for)
DOCS = [
    ("01_Ananya_Sharma_Lipid_Profile.pdf", "MD-000001", dict(
        type="Lab Report", subject="Lipid Profile", department="Pathology", doctor=MEERA, body=[
            "Total Cholesterol: 182 mg/dL (Reference below 200)", "LDL Cholesterol: 104 mg/dL (Reference below 130)",
            "HDL Cholesterol: 52 mg/dL (Reference above 40)", "Triglycerides: 128 mg/dL (Reference below 150)"]),
     date(2026, 12, 17), {}, "Existing patient is matched automatically by the UHID."),
    ("02_Rahul_Verma_Ultrasound_Abdomen.pdf", "MD-000002", dict(
        type="Radiology Report", subject="Ultrasound Abdomen", department="Radiology", doctor=ARJUN, body=[
            "Technique: Transabdominal ultrasound", "Findings: Placeholder text for demonstration only.",
            "Radiologist: Dr. Nisha Pillai"]),
     date(2026, 12, 16), {}, "Radiology report; type and subject are filled in automatically."),
    ("03_Meena_Iyer_Consultation_Note.docx", "MD-000003", dict(
        type="Consultation Note", subject="Follow-up consultation", department="General Medicine", doctor=MEERA, body=[
            "Reason for visit: Follow-up of earlier reports", "Vitals recorded: BP 116/74 mmHg, Pulse 70 /min, Weight 63 kg",
            "Notes: Reports reviewed with the patient.", "Next review: in two months."]),
     date(2026, 12, 18), {}, "Word document - read directly without OCR."),
    ("04_Karthik_Subramanian_Prescription.pdf", "MD-000004", dict(
        type="Prescription", subject="Prescription - ankle sprain", department="General Medicine", doctor=MEERA, body=[
            "Rx", "1. Tab. Paracetamol 500 mg - 1 tablet three times a day - 3 days",
            "2. Crepe bandage - as advised", "Advice: Rest and elevate. Review after one week."]),
     date(2026, 12, 15), {}, "Prescription for a patient who already has an insurance claim on file."),
    ("05_Fatima_Begum_Kidney_Function_SCAN.png", "MD-000005", dict(
        type="Lab Report", subject="Kidney Function Test", department="Pathology", doctor=MEERA, body=[
            "Serum Creatinine: 0.9 mg/dL (Reference 0.6 - 1.2)", "Blood Urea: 28 mg/dL (Reference 15 - 40)",
            "Uric Acid: 4.6 mg/dL (Reference 2.4 - 6.0)"]),
     date(2026, 12, 14), {"png": True}, "Scanned-looking photo: OCR is used. Check the confidence labels."),
    ("06_Arun_Prakash_Discharge_Summary.pdf", "MD-000006", dict(
        type="Discharge Summary", subject="Discharge summary", department="General Medicine", doctor=MEERA, body=[
            "Length of stay: 2 days", "Discharge condition: Stable", "Follow-up: As advised by the treating doctor."]),
     date(2026, 12, 12), {}, "Discharge summary - lands on the timeline at the discharge date."),
    ("07_Lakshmi_Narayanan_AGE_CONFLICT.pdf", "MD-000007", dict(
        type="Consultation Note", subject="Routine review", department="General Medicine", doctor=MEERA, body=[
            "Reason for visit: Routine review", "Vitals recorded: BP 126/78 mmHg, Pulse 72 /min, Weight 60 kg",
            "Next review: in three months."]),
     date(2026, 12, 18), {"age_override": 17}, "Printed age (17) conflicts with the record (71): flagged for human verification."),
    ("08_Vikram_Singh_Admission_Form.docx", "MD-000008", dict(
        type="Admission Form", subject="Planned admission", department="General Medicine", doctor=MEERA, body=[
            "Admission type: Planned", "Bed: General Ward 2, Bed 5", "Attendant: Gurpreet Singh (brother)"]),
     date(2026, 12, 17), {}, "Admission form for an existing patient."),
    ("09_NEW_PATIENT_Suresh_Kumar_Lab_Report.pdf", "MD-000009", dict(
        type="Lab Report", subject="Complete Blood Count (CBC)", department="Pathology", doctor=ARJUN, body=[
            "Haemoglobin: 14.2 g/dL (Reference 13.0 - 17.0)", "Total WBC Count: 7,100 /cumm (Reference 4,000 - 11,000)",
            "Platelet Count: 2.6 lakh/cumm (Reference 1.5 - 4.1)"]),
     date(2026, 12, 17), {}, "Patient not in the system: choose 'Create new patient from these details'."),
    ("10_NEW_PATIENT_Divya_Menon_Consultation_SCAN.png", "MD-000010", dict(
        type="Consultation Note", subject="General consultation", department="General Medicine", doctor=MEERA, body=[
            "Reason for visit: General consultation", "Vitals recorded: BP 110/70 mmHg, Pulse 76 /min, Weight 55 kg",
            "Next review: as advised."]),
     date(2026, 12, 19), {"png": True, "omit": ("gender",)}, "New patient on a scan with the gender missing: fill it in by hand."),
]


def main():
    OUT.mkdir(exist_ok=True)
    rows = []
    for i, (name, mrn, spec, when, opts, note) in enumerate(DOCS, 1):
        patient = BY_MRN.get(mrn) or NEW_PATIENTS[mrn]
        lines = fx.compose(spec, patient, when, opts.get("age_override"), opts.get("omit", ()))
        path = fx.render(OUT / name, lines, seed=40 + i)
        rows.append((path.name, patient["full_name"], spec["type"], path.suffix[1:].upper(), note))

    md = ["# MEDOCS - 10 extra documents for future demos", "",
          "All records are synthetic. Sign in as **nurse.priya** (Staff login) -> **Upload & auto-fill** and pick a file.",
          "Then sign in as **dr.meera** or **dr.arjun** to verify it.", "",
          "| # | File | Patient | Type | Format | What to look for |", "|---|---|---|---|---|---|"]
    for n, (f, who, t, fmt, note) in enumerate(rows, 1):
        md.append(f"| {n} | `{f}` | {who} | {t} | {fmt} | {note} |")
    md += ["", "Tip: files 09 and 10 belong to patients that do not exist yet - they show the *create new patient* flow."]
    (OUT / "INDEX.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"Wrote {len(rows)} documents + INDEX.md to {OUT}")


if __name__ == "__main__":
    main()
