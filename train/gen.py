"""Synthetic training documents with automatic labels. Six different layouts; every value is fictional.

Layouts 0-3 are used for training. Layouts 4-5 are never seen while developing the models, so they give an honest
test of how well a model copes with a document format it has not met before.
"""
import random
from datetime import date, timedelta

FIRST_M = ["Rahul", "Arjun", "Karthik", "Suresh", "Vikram", "Aravind", "Manoj", "Naveen", "Prakash", "Sanjay", "Imran", "Daniel", "Joseph", "Mohan", "Ravi", "Deepak", "Harish", "Sathish", "Gopal", "Ashok"]
FIRST_F = ["Ananya", "Meena", "Fatima", "Lakshmi", "Divya", "Priya", "Kavya", "Sneha", "Nandini", "Revathi", "Shalini", "Pooja", "Anjali", "Mary", "Sara", "Jaya", "Geetha", "Radha", "Swathi", "Ishita"]
LAST = ["Sharma", "Verma", "Iyer", "Subramanian", "Begum", "Prakash", "Narayanan", "Menon", "Rao", "Krishnan", "Pillai", "Nair", "Reddy", "Gupta", "Khan", "Das", "Joseph", "Mehta", "Patel", "Singh", "Kumar", "Raman", "Bose", "Chandran"]
CITIES = ["Coimbatore", "Chennai", "Madurai", "Salem", "Trichy", "Bengaluru", "Hyderabad", "Kochi", "Pune", "Mysuru", "Erode", "Vellore"]
STREETS = ["Lake View Road", "Gandhi Nagar", "Temple Street", "Race Course Road", "Market Lane", "Anna Salai", "Park Avenue", "MG Road", "Nehru Street", "Rose Garden Lane", "Station Road", "Church Road"]
HOSPITALS = ["CITY CARE HOSPITAL", "SUNRISE MEDICAL CENTRE", "LAKEVIEW GENERAL HOSPITAL", "GREEN VALLEY CLINIC", "RIVERSIDE MULTISPECIALITY HOSPITAL", "METRO HEALTH INSTITUTE", "ST. MARY'S HOSPITAL"]
DEPTS = {"Lab Report": ["Pathology", "Biochemistry", "Haematology", "Microbiology"], "Prescription": ["General Medicine", "Cardiology", "Endocrinology", "Orthopaedics"],
         "Consultation Note": ["General Medicine", "Cardiology", "Orthopaedics", "Dermatology", "ENT"], "Radiology Report": ["Radiology", "Imaging"],
         "Discharge Summary": ["General Surgery", "Internal Medicine", "Obstetrics"], "Admission Form": ["Emergency", "General Medicine", "Paediatrics"],
         "Insurance / Billing": ["Accounts", "Billing", "Insurance Desk"]}
TITLES = {"Lab Report": ["LABORATORY REPORT", "PATHOLOGY RESULTS", "INVESTIGATION REPORT", "LAB TEST REPORT"],
          "Prescription": ["PRESCRIPTION", "Rx", "MEDICATION ORDER", "DOCTOR'S PRESCRIPTION"],
          "Consultation Note": ["OUTPATIENT CONSULTATION NOTE", "OPD NOTE", "CLINIC VISIT NOTE", "PROGRESS NOTE"],
          "Radiology Report": ["RADIOLOGY REPORT", "IMAGING REPORT", "X-RAY REPORT", "SCAN REPORT"],
          "Discharge Summary": ["DISCHARGE SUMMARY", "DISCHARGE NOTE", "SUMMARY AT DISCHARGE"],
          "Admission Form": ["ADMISSION FORM", "PATIENT REGISTRATION FORM", "IP ADMISSION RECORD"],
          "Insurance / Billing": ["INSURANCE CLAIM SUMMARY", "BILLING STATEMENT", "CLAIM FORM", "INVOICE"]}
DATE_LABELS = {"Lab Report": ["Report Date", "Collected on", "Date"], "Prescription": ["Date", "Issued on"], "Consultation Note": ["Date of Visit", "Visit Date", "Date"],
               "Radiology Report": ["Report Date", "Date"], "Discharge Summary": ["Date of Discharge", "Discharge Date"],
               "Admission Form": ["Date of Admission", "Admission Date"], "Insurance / Billing": ["Date", "Bill Date"]}
SUBJECTS = {"Lab Report": ["Complete Blood Count (CBC)", "Lipid Profile", "Fasting Glucose and HbA1c", "Kidney Function Test", "Liver Function Test", "Thyroid Profile", "Vitamin D and B12"],
            "Prescription": ["Fever and cold", "Hypertension follow-up", "Diabetes management", "Joint pain", "Skin allergy"],
            "Consultation Note": ["Annual check-up", "Knee discomfort", "Routine cardiology review", "Scheduled follow-up", "Persistent cough", "Back pain"],
            "Radiology Report": ["Chest X-ray (PA view)", "Ultrasound abdomen", "X-ray right knee", "MRI lumbar spine"],
            "Discharge Summary": ["Appendectomy", "Normal delivery", "Fracture fixation", "Pneumonia treatment"],
            "Admission Form": ["Planned surgery", "Emergency admission", "Observation"], "Insurance / Billing": ["Claim for hospitalisation", "Outpatient billing", "Health insurance claim"]}
TESTS = [("Haemoglobin", "g/dL", (9, 17), "12.0 - 15.5"), ("Total WBC Count", "/cumm", (4000, 11000), "4,000 - 11,000"), ("Platelet Count", "lakh/cumm", (1.2, 4.5), "1.5 - 4.1"),
         ("Total Cholesterol", "mg/dL", (140, 260), "below 200"), ("LDL Cholesterol", "mg/dL", (70, 170), "below 130"), ("HDL Cholesterol", "mg/dL", (30, 70), "above 40"),
         ("Triglycerides", "mg/dL", (90, 250), "below 150"), ("Fasting Plasma Glucose", "mg/dL", (70, 160), "70 - 100"), ("HbA1c", "%", (4.8, 9.0), "below 5.7"),
         ("Serum Creatinine", "mg/dL", (0.6, 1.8), "0.6 - 1.2"), ("Blood Urea", "mg/dL", (15, 55), "15 - 40"), ("TSH", "uIU/mL", (0.3, 8.0), "0.4 - 4.0"),
         ("SGPT (ALT)", "U/L", (12, 90), "below 45"), ("Vitamin D", "ng/mL", (8, 60), "30 - 100"), ("Vitamin B12", "pg/mL", (150, 900), "200 - 900")]
MEDS = [("Metformin", "500 mg", "1-0-1", "30 days"), ("Amlodipine", "5 mg", "0-0-1", "30 days"), ("Paracetamol", "650 mg", "1-1-1", "3 days"), ("Atorvastatin", "10 mg", "0-0-1", "60 days"),
        ("Cetirizine", "10 mg", "0-0-1", "5 days"), ("Pantoprazole", "40 mg", "1-0-0", "14 days"), ("Azithromycin", "500 mg", "1-0-0", "3 days"), ("Telmisartan", "40 mg", "1-0-0", "30 days"),
        ("Ibuprofen", "400 mg", "1-0-1", "5 days"), ("Levothyroxine", "50 mcg", "1-0-0", "60 days")]
FINDINGS = ["Lung fields are clear. No focal consolidation.", "Heart size is within normal limits.", "No acute bony injury seen.", "Mild fatty liver changes noted.", "Degenerative changes in lumbar vertebrae."]
MONTH = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
FULL_MONTH = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

TRAIN_LAYOUTS = (0, 1, 2, 3)
TEST_LAYOUTS = (4, 5)


class B:
    """Text builder that records the character span of every labelled value."""
    def __init__(self):
        self.t, self.spans, self.marks = "", [], []

    def w(self, text, field=None):
        if field:
            self.spans.append((len(self.t), len(self.t) + len(text), field))
        self.t += text
        return self

    def nl(self, n=1):
        self.t += "\n" * n
        return self

    def mark(self, tag):
        self.marks.append((len(self.t), tag))


def typo(s, rng, p=0.05):
    if len(s) > 4 and rng.random() < p:
        i = rng.randrange(1, len(s) - 1)
        return s[:i] + s[i + 1:] if rng.random() < .5 else s[:i] + s[i] + s[i:]
    return s


def person(rng):
    gender = rng.choice(["Male", "Female"])
    name = f"{rng.choice(FIRST_M if gender == 'Male' else FIRST_F)} {rng.choice(LAST)}"
    dob = date(rng.randint(1940, 2015), rng.randint(1, 12), rng.randint(1, 28))
    when = date(2026, rng.randint(1, 12), rng.randint(1, 28))
    age = when.year - dob.year - ((when.month, when.day) < (dob.month, dob.day))
    bg = rng.choice(["A", "B", "O", "AB"]) + rng.choice(["+", "-"])
    city = rng.choice(CITIES)
    dr = f"{rng.choice(FIRST_M + FIRST_F)} {rng.choice(LAST)}"
    return dict(name=name, gender=gender, dob=dob, when=when, age=age, bg=bg, mrn=f"MD-{rng.randint(1, 999999):06d}",
                phone=f"{rng.choice(['9', '8', '7', '6'])}{rng.randint(1000, 9999)} {rng.randint(10000, 99999)}",
                address=f"{rng.randint(1, 250)}, {rng.choice(STREETS)}, {city}", doctor=dr)


def fmt_date(d, rng, style=None):
    style = style or rng.choice(["dmy", "dmy-", "d mon y", "iso", "mon d, y", "d month y"])
    return {"dmy": d.strftime("%d/%m/%Y"), "dmy-": d.strftime("%d-%m-%Y"), "d mon y": f"{d.day} {MONTH[d.month - 1]} {d.year}", "iso": d.isoformat(),
            "mon d, y": f"{MONTH[d.month - 1]} {d.day}, {d.year}", "d month y": f"{d.day} {FULL_MONTH[d.month - 1]} {d.year}"}[style]


def fmt_gender(g, rng, short=None):
    short = rng.random() < .3 if short is None else short
    return g[0] if short else g


def fmt_age(a, rng):
    return rng.choice([f"{a}", f"{a}", f"{a} yrs", f"{a} Years", f"{a}Y"])


def fmt_bg(bg, rng):
    return rng.choice([bg, bg, bg.replace("+", " positive").replace("-", " negative"), bg.replace("+", " Pos").replace("-", " Neg"), bg.replace("+", " +ve").replace("-", " -ve")])


def fmt_phone(p, rng):
    d = p.replace(" ", "")
    return rng.choice([f"+91 {p}", p, f"+91-{d[:5]}-{d[5:]}", d, f"+91 {d}"])


def fmt_dr(dr, rng):
    return rng.choice([f"Dr. {dr}", f"Dr. {dr}", f"Dr {dr}", f"DR. {dr.upper()}"])


# label synonyms (shared by all layouts)
LAB = {"full_name": ["Patient Name", "Name", "Name of Patient", "Pt Name", "Patient"], "age": ["Age"], "gender": ["Sex", "Gender"], "dob": ["Date of Birth", "DOB", "D.O.B", "Birth Date"],
       "blood_group": ["Blood Group", "Blood Grp", "Blood Type"], "phone": ["Mobile", "Phone", "Contact No", "Mobile No", "Tel"], "address": ["Address", "Residence", "Addr"],
       "mrn": ["UHID", "MRN", "Patient ID", "Reg No", "IP No"], "doctor": ["Doctor", "Referred by", "Consultant", "Physician", "Ref. by"], "department": ["Department", "Dept", "Unit"],
       "subject": ["Subject", "Test Name", "Procedure", "Reason for visit", "Study", "Panel"]}


def make_doc(rng, layout, dtype=None):
    p = person(rng)
    dtype = dtype or rng.choice(list(TITLES))
    b = B()
    dept = rng.choice(DEPTS[dtype])
    subject = rng.choice(SUBJECTS[dtype])
    dlabel = rng.choice(DATE_LABELS[dtype])
    present = {k: (rng.random() > 0.1) for k in ["age", "gender", "dob", "blood_group", "phone", "address", "mrn", "doctor", "department", "subject"]}
    if dtype in ("Insurance / Billing", "Admission Form"):
        present["doctor"] = present["doctor"] and rng.random() < .5
    vals = {"full_name": p["name"], "age": fmt_age(p["age"], rng), "gender": fmt_gender(p["gender"], rng), "dob": fmt_date(p["dob"], rng), "blood_group": fmt_bg(p["bg"], rng),
            "phone": fmt_phone(p["phone"], rng), "address": p["address"], "mrn": p["mrn"], "doctor": fmt_dr(p["doctor"], rng), "department": dept, "subject": subject,
            "doc_date": fmt_date(p["when"], rng)}
    lab = {k: typo(rng.choice(v), rng) for k, v in LAB.items()}
    lab["doc_date"] = dlabel
    gold = {"full_name": p["name"], "age": p["age"], "gender": p["gender"], "dob": p["dob"].isoformat(), "blood_group": p["bg"], "phone": p["phone"].replace(" ", ""),
            "address": p["address"], "mrn": p["mrn"], "doctor": p["doctor"], "department": dept, "subject": subject, "doc_date": p["when"].isoformat()}
    for k, v in present.items():
        if not v:
            gold.pop(k, None)
    hosp, title = rng.choice(HOSPITALS), rng.choice(TITLES[dtype])
    order = ["department", "subject", "full_name", "age", "gender", "dob", "blood_group", "phone", "address", "mrn", "doctor", "doc_date"]

    def want(k):
        return k == "full_name" or k == "doc_date" or present.get(k, True)

    # ---------------- header
    if rng.random() < 0.92:
        b.w(f"{hosp} - {title}" if layout != 4 else f"{hosp}\n{title}").nl()
    if layout == 0:                                   # "Label: value" per line
        for k in order:
            if want(k):
                if k == "age" and want("gender") and rng.random() < .4:
                    b.w("Age/Sex: ").w(vals["age"], "age").w(" / ").w(vals["gender"], "gender").nl()
                    continue
                if k == "gender" and "Age/Sex" in b.t.split("\n")[-2]:
                    continue
                b.mark(k)
                b.w(f"{lab[k]}: ").w(vals[k], k).nl()
    elif layout == 1:                                 # padded table, short labels
        short = {"full_name": "Pt Name", "age": "Age", "gender": "Sex", "dob": "DOB", "blood_group": "Blood Grp", "phone": "Phone", "address": "Addr", "mrn": "Reg No",
                 "doctor": "Ref By", "department": "Dept", "subject": "Subject", "doc_date": "Date"}
        for k in order:
            if want(k):
                b.mark(k)
                b.w(short[k].ljust(rng.choice([12, 14, 16]))).w(": ").w(vals[k], k).nl()
    elif layout == 2:                                 # several fields per line, pipe separated
        groups = [["department", "subject"], ["full_name", "age", "gender"], ["dob", "blood_group", "phone"], ["mrn", "doctor"], ["address"], ["doc_date"]]
        for g in groups:
            g = [k for k in g if want(k)]
            for n, k in enumerate(g):
                if n == 0:
                    b.mark(k)
                else:
                    b.w(" | ")
                b.w(f"{lab[k]}: ").w(vals[k], k)
            if g:
                b.nl()
    elif layout == 3:                                 # narrative paragraph
        honorific = "Mr." if p["gender"] == "Male" else rng.choice(["Ms.", "Mrs."])
        b.mark("full_name")
        b.w("This is to record that ").w(honorific + " ").w(vals["full_name"], "full_name")
        if want("age"):
            b.w(", a ").w(str(p["age"]), "age").w("-year-old ")
            if want("gender"):
                b.w(p["gender"].lower() if rng.random() < .5 else p["gender"], "gender")
            else:
                b.w("patient")
        if want("dob"):
            b.w(" (born ").w(vals["dob"], "dob").w(")")
        if want("address"):
            b.w(", residing at ").w(vals["address"], "address")
        b.w(", was seen")
        if want("department"):
            b.w(" in the ").w(dept, "department").w(" department")
        if want("doctor"):
            b.w(" by ").w(vals["doctor"], "doctor")
        b.w(" on ").w(vals["doc_date"], "doc_date")
        if want("subject"):
            b.w(" for ").w(subject, "subject")
        b.w(".").nl()
        extra = []
        if want("mrn"):
            extra.append(("UHID ", vals["mrn"], "mrn"))
        if want("blood_group"):
            extra.append(("Blood group ", vals["blood_group"], "blood_group"))
        if want("phone"):
            extra.append(("Contact ", vals["phone"], "phone"))
        b.mark("mrn")
        for n, (pre, v, f) in enumerate(extra):
            b.w(", " if n else "Registered details: ").w(pre).w(v, f)
        if extra:
            b.w(".").nl()
    elif layout == 4:                                 # form with dotted leaders and CAPITAL labels
        for k in order:
            if want(k):
                b.mark(k)
                L = (dlabel if k == "doc_date" else lab[k]).upper()
                b.w(L + " " + "." * rng.randint(4, 12) + " ").w(vals[k], k).nl()
    else:                                             # layout 5: key=value packed with semicolons
        parts = [k for k in order if want(k)]
        rng.shuffle(parts)
        keyname = {"full_name": "name", "age": "age", "gender": "sex", "dob": "dob", "blood_group": "bg", "phone": "ph", "address": "addr", "mrn": "id", "doctor": "dr",
                   "department": "dept", "subject": "re", "doc_date": "dt"}
        b.mark("full_name")
        for n, k in enumerate(parts):
            if n and n % 4 == 0:
                b.w(";").nl().mark(k)
            elif n:
                b.w("; ")
            b.w(f"{keyname[k]}=").w(vals[k], k)
        b.nl()
    b.nl()

    # ---------------- body (also used for the answer model)
    qa = []
    body_style = {0: "colon", 1: "colon", 2: "pipe", 3: "sentence", 4: "dots", 5: "colon"}[layout]

    def line(label, value, tag):
        b.mark(tag)
        if body_style == "pipe":
            b.w(f"{label} | {value}")
        elif body_style == "sentence":
            b.w(f"The {label} was {value}.")
        elif body_style == "dots":
            b.w(f"{label.upper()} ........ {value}")
        else:
            b.w(f"{label}: {value}")
        b.nl()

    if dtype == "Lab Report":
        for name, unit, (lo, hi), ref in rng.sample(TESTS, rng.randint(3, 6)):
            v = round(rng.uniform(lo, hi), 1) if hi < 100 else int(rng.uniform(lo, hi))
            line(name, f"{v:,} {unit} (Reference {ref})", ("test", name))
    elif dtype == "Prescription":
        for name, dose, freq, days in rng.sample(MEDS, rng.randint(2, 4)):
            line(rng.choice(["Tab.", "Cap.", "Tablet"]) + " " + name, f"{dose} {freq} x {days}", ("med", name))
        if rng.random() < .5:
            b.w("Advice: drink plenty of fluids").nl()
    elif dtype == "Consultation Note":
        bp = f"{rng.randint(105, 160)}/{rng.randint(65, 100)}"
        line("Vitals recorded", f"BP {bp} mmHg, Pulse {rng.randint(60, 98)} /min, Weight {rng.randint(48, 98)} kg", ("vitals", "bp"))
        line("Notes", rng.choice(["Review if no improvement", "Continue present medication", "Lifestyle advice given", "Investigations requested"]), ("note", ""))
    elif dtype == "Radiology Report":
        line("Technique", rng.choice(["Standard PA view", "Axial sections", "Real-time grey scale"]), ("technique", ""))
        line("Findings", rng.choice(FINDINGS), ("findings", ""))
        line("Radiologist", f"Dr. {rng.choice(FIRST_F)} {rng.choice(LAST)}", ("radiologist", ""))
    elif dtype == "Discharge Summary":
        line("Date of Admission", fmt_date(p["when"] - timedelta(days=rng.randint(2, 9)), rng), ("admit", ""))
        line("Procedure", rng.choice(["Uneventful recovery", "Wound healing well", "Stable at discharge"]), ("course", ""))
        line("Follow-up", rng.choice(["after 2 weeks", "after 1 month", "as advised"]), ("followup", ""))
    elif dtype == "Admission Form":
        line("Ward", rng.choice(["General Ward", "ICU", "Private Room 204", "Day Care"]), ("ward", ""))
        line("Insurance", rng.choice(["Self pay", "Cashless", "Corporate"]), ("ins", ""))
    else:
        line("Claim No", f"CL-{rng.randint(10000, 99999)}", ("claim", ""))
        amt = rng.randint(1500, 190000)
        line("Total Amount", f"INR {amt:,}", ("amount", ""))
    b.nl().w("Synthetic demonstration record - not real patient data.")

    text = b.t
    # ---------------- question/answer pairs: gold = index of the lines that answer the question
    lines = text.split("\n")
    nonempty = [i for i, ln in enumerate(lines) if ln.strip()]

    def line_of(pos):
        return text[:pos].count("\n")

    def gold_for_tag(pred):
        return sorted({line_of(pos) for pos, tag in b.marks if pred(tag)})

    def gold_for_field(f):
        return sorted({line_of(s) for s, e, fl in b.spans if fl == f})

    for pos, tag in b.marks:
        if isinstance(tag, tuple) and tag[0] == "test":
            n = tag[1]
            for q in rng.sample([f"What was the {n} value?", f"{n} result", f"{n}", f"show {n} levels", f"how much {n}", f"{n} reading"], 3):
                qa.append((q, [line_of(pos)]))
    meds = gold_for_tag(lambda t: isinstance(t, tuple) and t[0] == "med")
    if meds:
        for q in rng.sample(["Which medicines were listed?", "medicines prescribed", "what drugs were given", "list the medications", "tablets and dosage"], 3):
            qa.append((q, meds))
    vit = gold_for_tag(lambda t: isinstance(t, tuple) and t[0] == "vitals")
    if vit:
        for q in rng.sample(["blood pressure", "BP readings", "what was the pulse rate", "patient weight", "vitals recorded", "blood pressure readings"], 3):
            qa.append((q, vit))
    for tagname, qs in {"findings": ["What were the findings?", "radiology findings", "scan findings"], "amount": ["total claim amount", "how much was billed", "bill amount"],
                        "claim": ["claim number", "what is the claim no"], "followup": ["when is the follow-up", "follow up advice"], "ward": ["which ward", "ward details"]}.items():
        g = gold_for_tag(lambda t, tn=tagname: isinstance(t, tuple) and t[0] == tn)
        if g:
            qa.append((rng.choice(qs), g))
    fq = {"doctor": ["Who is the doctor?", "doctor name", "referred by whom", "which physician"], "age": ["What is the patient's age?", "age of the patient"], "phone": ["phone number", "contact number", "mobile number"],
          "address": ["patient address", "where does the patient live"], "blood_group": ["blood group", "what is the blood group"], "dob": ["date of birth", "when was the patient born"],
          "mrn": ["UHID number", "patient id", "record number"], "department": ["which department", "department name"]}
    for f, qs in fq.items():
        g = gold_for_field(f)
        if g:
            qa.append((rng.choice(qs), g))
    return dict(text=text, spans=b.spans, doc_type=dtype, gold=gold, qa=qa, layout=layout, n_lines=len(lines))


def make_dataset(n_per_layout, layouts, seed):
    rng = random.Random(seed)
    return [make_doc(rng, lay) for lay in layouts for _ in range(n_per_layout)]


if __name__ == "__main__":
    d = make_dataset(1, range(6), 1)
    for x in d:
        print("=" * 70, "layout", x["layout"], x["doc_type"])
        print(x["text"])
        print(x["spans"][:4], x["qa"][:2])
