"""Built-in synthetic demo data for MEDOCS: users, patients, documents (with workflow states) and timeline entries.
Dates are relative to the day the demo is seeded, so charts and timelines always look current.
"""

DEMO_USERS = [
    ("admin", "Hospital Administrator", "admin", "Administration", "Admin@123"),
    ("dr.meera", "Dr. Meera Krishnan", "doctor", "General Medicine", "Doctor@123"),
    ("dr.arjun", "Dr. Arjun Rao", "doctor", "Cardiology", "Doctor@123"),
    ("nurse.priya", "Priya Nair", "staff", "Front Desk / Records", "Staff@123"),
    ("nurse.kavin", "Kavin Raj", "staff", "Ward Nursing", "Staff@123"),
]
DOCTOR_USERNAME = {"Dr. Meera Krishnan": "dr.meera", "Dr. Arjun Rao": "dr.arjun"}

DEMO_PATIENTS = [
    dict(mrn="MD-000001", full_name="Ananya Sharma", gender="Female", dob="1992-03-14",
         blood_group="B+", phone="+91 98765 43210", address="12, Lake View Road, Coimbatore"),
    dict(mrn="MD-000002", full_name="Rahul Verma", gender="Male", dob="1974-08-02",
         blood_group="O+", phone="+91 91234 56780", address="45, Gandhi Nagar, Chennai"),
    dict(mrn="MD-000003", full_name="Meena Iyer", gender="Female", dob="1985-05-21",
         blood_group="A+", phone="+91 99887 66554", address="8, Temple Street, Madurai"),
    dict(mrn="MD-000004", full_name="Karthik Subramanian", gender="Male", dob="1997-11-09",
         blood_group="AB+", phone="+91 90030 11223", address="23, Race Course Road, Coimbatore"),
    dict(mrn="MD-000005", full_name="Fatima Begum", gender="Female", dob="1963-01-30",
         blood_group="O-", phone="+91 98430 77889", address="7, Market Lane, Salem"),
    dict(mrn="MD-000006", full_name="Arun Prakash", gender="Male", dob="1979-09-17",
         blood_group="B-", phone="+91 94440 55667", address="102, Anna Salai, Chennai"),
    dict(mrn="MD-000007", full_name="Lakshmi Narayanan", gender="Female", dob="1955-04-05",
         blood_group="A-", phone="+91 97910 33445", address="3, Gandhipuram, Coimbatore"),
    dict(mrn="MD-000008", full_name="Vikram Singh", gender="Male", dob="1988-12-12",
         blood_group="O+", phone="+91 98200 12345", address="56, Park Avenue, Trichy"),
]

MEERA, ARJUN = "Dr. Meera Krishnan", "Dr. Arjun Rao"

# status: verified | submitted | pending | rejected      ago = days before the seed date
DEMO_DOCS = [
    # ---------------- Ananya Sharma
    dict(key="a1", mrn="MD-000001", type="Consultation Note", ago=100, status="verified", fmt="pdf", uploader="nurse.priya",
         subject="Routine annual check-up", department="General Medicine", doctor=MEERA, body=[
             "Reason for visit: Routine annual check-up",
             "Vitals recorded: BP 118/76 mmHg, Pulse 72 /min, Weight 58 kg",
             "Notes: General examination completed. Routine tests requested.",
             "Next review: as advised by the consulting doctor."]),
    dict(key="a2", mrn="MD-000001", type="Lab Report", ago=31, status="verified", fmt="pdf", uploader="nurse.kavin",
         subject="Complete Blood Count (CBC)", department="Pathology", doctor=MEERA, body=[
             "Haemoglobin: 12.8 g/dL (Reference 12.0 - 15.5)",
             "Total WBC Count: 6,400 /cumm (Reference 4,000 - 11,000)",
             "Platelet Count: 2.4 lakh/cumm (Reference 1.5 - 4.1)",
             "RBC Count: 4.5 million/cumm (Reference 3.8 - 4.8)",
             "Haematocrit: 38 % (Reference 36 - 46)"]),
    dict(key="a3", mrn="MD-000001", type="Prescription", ago=2, status="submitted", fmt="docx", uploader="nurse.priya",
         subject="Prescription - seasonal fever", department="General Medicine", doctor=MEERA, body=[
             "Rx",
             "1. Tab. Paracetamol 500 mg - 1 tablet three times a day - 3 days",
             "2. Syrup Cough Relief - 10 ml twice a day - 5 days",
             "3. Tab. Vitamin C 500 mg - once daily - 7 days",
             "Advice: Plenty of fluids. Review if symptoms persist."]),
    # ---------------- Rahul Verma
    dict(key="r1", mrn="MD-000002", type="Consultation Note", ago=75, status="verified", fmt="pdf", uploader="nurse.priya",
         subject="Cardiology review", department="Cardiology", doctor=ARJUN, body=[
             "Reason for visit: Routine cardiology review",
             "Vitals recorded: BP 132/84 mmHg, Pulse 78 /min, Weight 82 kg",
             "Investigations requested: Lipid profile, ECG",
             "Next review: after reports are available."]),
    dict(key="r2", mrn="MD-000002", type="Lab Report", ago=40, status="verified", fmt="png", uploader="nurse.kavin",
         subject="Lipid Profile", department="Pathology", doctor=ARJUN, body=[
             "Total Cholesterol: 214 mg/dL (Reference below 200)",
             "LDL Cholesterol: 138 mg/dL (Reference below 130)",
             "HDL Cholesterol: 44 mg/dL (Reference above 40)",
             "Triglycerides: 160 mg/dL (Reference below 150)",
             "VLDL Cholesterol: 32 mg/dL (Reference 5 - 40)"]),
    dict(key="r3", mrn="MD-000002", type="Radiology Report", ago=6, status="rejected", fmt="pdf", uploader="nurse.priya",
         subject="Chest X-ray (PA view)", department="Radiology", doctor=ARJUN, age_override=25,
         note="The age printed on this report (25) does not match Rahul's record (52). Please check the report header and correct it.",
         body=["Technique: Standard PA view", "Findings: Placeholder text for demonstration only.",
               "Radiologist: Dr. Nisha Pillai"]),
    dict(key="r4", mrn="MD-000002", type="Consultation Note", ago=17, status="submitted", fmt="pdf", uploader="nurse.kavin",
         subject="Cardiology follow-up visit", department="Cardiology", doctor=ARJUN, body=[
             "Reason for visit: Follow-up of earlier review",
             "Vitals recorded: BP 128/82 mmHg, Pulse 74 /min, Weight 81 kg",
             "Notes: Reports discussed with the patient.",
             "Next review: in four weeks."]),
    # ---------------- Meena Iyer
    dict(key="m1", mrn="MD-000003", type="Lab Report", ago=24, status="verified", fmt="pdf", uploader="nurse.priya",
         subject="Thyroid Profile", department="Pathology", doctor=MEERA, body=[
             "TSH: 2.8 mIU/L (Reference 0.4 - 4.0)",
             "Free T4: 1.1 ng/dL (Reference 0.8 - 1.8)",
             "Free T3: 3.0 pg/mL (Reference 2.3 - 4.2)"]),
    dict(key="m2", mrn="MD-000003", type="Prescription", ago=14, status="verified", fmt="docx", uploader="nurse.kavin",
         subject="Prescription - supplements", department="General Medicine", doctor=MEERA, body=[
             "Rx",
             "1. Tab. Calcium + Vitamin D3 - once daily - 30 days",
             "2. Tab. Multivitamin - once daily - 30 days",
             "Advice: Review after one month."]),
    # ---------------- Karthik Subramanian
    dict(key="k1", mrn="MD-000004", type="Radiology Report", ago=9, status="pending", fmt="pdf", uploader="nurse.kavin",
         subject="X-ray Right Knee (AP and Lateral)", department="Radiology", doctor=MEERA,
         omit=("gender", "blood_group"),
         body=["Technique: AP and lateral views", "Findings: Placeholder text for demonstration only.",
               "Radiologist: Dr. Nisha Pillai"]),
    dict(key="k2", mrn="MD-000004", type="Insurance / Billing", ago=8, status="verified", fmt="pdf", uploader="nurse.priya",
         subject="Insurance claim - OPD visit", department="Accounts", doctor=None, body=[
             "Claim No: CLM-2026-0457",
             "Insurer: Sample Health Cover (demo)",
             "Policy No: SHC-884213",
             "Amount claimed: INR 4,800",
             "Claim status: Sent to insurer"]),
    # ---------------- Fatima Begum
    dict(key="f1", mrn="MD-000005", type="Admission Form", ago=120, status="verified", fmt="pdf", uploader="nurse.kavin",
         subject="Emergency admission", department="General Medicine", doctor=MEERA, body=[
             "Admission type: Emergency",
             "Bed: General Ward 3, Bed 12",
             "Attendant: Imran Begum (son)",
             "Attendant contact recorded at the front desk."]),
    dict(key="f2", mrn="MD-000005", type="Discharge Summary", ago=116, status="verified", fmt="pdf", uploader="nurse.kavin",
         subject="Discharge summary", department="General Medicine", doctor=MEERA, body=[
             "Length of stay: 4 days",
             "Discharge condition: Stable",
             "Follow-up: As advised by the treating doctor."]),
    dict(key="f3", mrn="MD-000005", type="Lab Report", ago=90, status="verified", fmt="pdf", uploader="nurse.priya",
         subject="Fasting Glucose and HbA1c", department="Pathology", doctor=MEERA, body=[
             "Fasting Plasma Glucose: 98 mg/dL (Reference 70 - 100)",
             "HbA1c: 5.6 % (Reference below 5.7)"]),
    # ---------------- Arun Prakash
    dict(key="u1", mrn="MD-000006", type="Consultation Note", ago=46, status="verified", fmt="pdf", uploader="nurse.priya",
         subject="General consultation", department="General Medicine", doctor=MEERA, body=[
             "Reason for visit: Knee discomfort for two weeks",
             "Vitals recorded: BP 124/80 mmHg, Pulse 76 /min, Weight 74 kg",
             "Notes: Medication prescribed. Review if no improvement."]),
    dict(key="u2", mrn="MD-000006", type="Prescription", ago=46, status="verified", fmt="pdf", uploader="nurse.priya",
         subject="Prescription - knee discomfort", department="General Medicine", doctor=MEERA, body=[
             "Rx",
             "1. Tab. Ibuprofen 400 mg - 1 tablet twice a day after food - 5 days",
             "2. Gel Diclofenac - apply twice a day - 7 days",
             "Advice: Review after two weeks if no improvement."]),
    # ---------------- Lakshmi Narayanan
    dict(key="l1", mrn="MD-000007", type="Radiology Report", ago=158, status="verified", fmt="png", uploader="nurse.kavin",
         subject="Chest X-ray (PA view)", department="Radiology", doctor=ARJUN, body=[
             "Technique: Standard PA view", "Findings: Placeholder text for demonstration only.",
             "Radiologist: Dr. Nisha Pillai"]),
    dict(key="l2", mrn="MD-000007", type="Consultation Note", ago=5, status="submitted", fmt="pdf", uploader="nurse.priya",
         subject="Cardiology follow-up", department="Cardiology", doctor=ARJUN, body=[
             "Reason for visit: Scheduled follow-up",
             "Vitals recorded: BP 130/80 mmHg, Pulse 70 /min, Weight 61 kg",
             "Next review: in six weeks."]),
    # ---------------- Vikram Singh  (uploaded, not yet linked to a patient record)
    dict(key="v1", mrn=None, doc_mrn="MD-000008", type="Lab Report", ago=3, status="pending", fmt="pdf", uploader="nurse.kavin",
         subject="Liver Function Test", department="Pathology", doctor=MEERA, body=[
             "Total Bilirubin: 0.8 mg/dL (Reference 0.3 - 1.2)",
             "SGOT (AST): 28 U/L (Reference 5 - 40)",
             "SGPT (ALT): 32 U/L (Reference 7 - 56)",
             "Alkaline Phosphatase: 92 U/L (Reference 44 - 147)"]),
]

# manual timeline entries: (mrn, days offset (negative = past, positive = upcoming), type, title, detail, added_by_username)
DEMO_ENTRIES = [
    ("MD-000001", +7, "Appointment", "Follow-up appointment", "Prescription review with Dr. Meera Krishnan", "nurse.priya"),
    ("MD-000001", -30, "Note", "Lab sample collected", "Collected at the lab counter", "nurse.kavin"),
    ("MD-000002", +3, "Appointment", "Cardiology review", "With Dr. Arjun Rao, OPD 2", "nurse.priya"),
    ("MD-000002", -30, "Note", "Duplicate report requested", "Patient asked for a printed copy of the lipid report", "nurse.priya"),
    ("MD-000005", -60, "Visit", "Post-discharge review visit", "Review visit at General Medicine OPD", "dr.meera"),
    ("MD-000005", -25, "Follow-up", "Reminder call made", "Patient reminded about the next review", "nurse.kavin"),
    ("MD-000006", -44, "Note", "Referral letter issued", "Letter handed to the patient", "nurse.priya"),
    ("MD-000007", +10, "Appointment", "Cardiology follow-up", "With Dr. Arjun Rao", "nurse.priya"),
]
