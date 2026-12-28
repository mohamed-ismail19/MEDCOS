# MEDOCS - Smart Healthcare Document & Patient Record Assistant

Internship Project 07. Staff upload a document -> OCR reads it and auto-fills the details -> staff confirm ->
a doctor verifies -> it lands on the patient's timeline. **Synthetic data only. No clinical decisions are made.**

## Quick start

```bash
# Python 3.10+ and Tesseract OCR must be installed
#   Windows: https://github.com/UB-Mannheim/tesseract/wiki  (then set TESSERACT_CMD in .env)
#   Ubuntu : sudo apt install tesseract-ocr        macOS: brew install tesseract
python -m venv venv
venv\Scripts\activate            # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python run.py                    # open http://127.0.0.1:8000
```
The first start creates the database, the demo users, **8 patients and 19 documents** automatically.
Start fresh any time with `python -m scripts.seed --reset`. Automated test: `python -m tests.test_flow` (90 checks).
API docs (for Postman): http://127.0.0.1:8000/docs

## Demo accounts

| Role | Login page | Username | Password |
|---|---|---|---|
| Administrator | `/admin-login.html` | admin | Admin@123 |
| Doctor | `/doctor-login.html` | dr.meera / dr.arjun | Doctor@123 |
| Nurse / Staff | `/staff-login.html` | nurse.priya / nurse.kavin | Staff@123 |

Each login page accepts only its own role.

## What is in each workspace

| | Admin | Doctor | Nurse / Staff |
|---|---|---|---|
| Dashboard with charts | system overview | verification overview | to-do overview |
| Verification queue + "verify next" | | yes | |
| Upload & OCR auto-fill | | | yes |
| My documents (sent-back first) | | | yes |
| Patients: record page, timeline, documents, ask-this-record | | yes | yes |
| Hospital-wide timeline (filters, search, CSV, print) | | yes | yes |
| Documents archive (search by patient / type / status / date) | | yes | yes |
| Ask the records (source-linked search) | | yes | yes |
| Quick patient search in the top bar | | yes | yes |
| Users & roles, password reset | yes | | |
| Team performance, activity log, system status | yes | | |
| My activity, my profile / change password | profile | yes | yes |

The administrator cannot see patient names or documents (least privilege).

## Built-in demo data

8 patients with 19 generated documents (PDF, Word, and scanned-image files) in every workflow state:
verified, waiting for the doctor, waiting for staff review, one **sent back with a doctor's note** (age conflict) and one
**not yet linked to a patient**. Timelines also hold appointments, visits and notes, so every screen has content.
Dates are relative to the day the demo is seeded.

## Extra documents for later (separate pack)

`MEDOCS_more_documents.zip` holds 10 more documents with an `INDEX.md`: existing patients, two **new patients**,
two **scans** (OCR), an **age conflict** and a missing field. Upload them as nurse.priya to demo more cases.
Regenerate them with `python -m scripts.make_more_documents`.

## Document workflow

```
Staff uploads -> OCR + auto-fill -> [pending] staff review, link patient -> [submitted]
     ^                                                                          |
     +---------- [rejected] doctor sends back with a note <---------------------+
                                                                                v
                                   [verified] doctor approves -> timeline event, blank profile fields filled
```

## Project structure

```
medocs/
  run.py  requirements.txt  .env.example
  backend/   main.py config.py database.py models.py security.py deps.py serializers.py
    routers/   auth admin patients documents rag timeline insights
    services/  ocr extractor rag llm audit timeline
  frontend/  index.html  *-login.html  admin|doctor|staff.html  css/style.css
    js/        common charts timeline views review login admin doctor staff
  scripts/   seed.py demo_data.py doc_factory.py make_samples.py make_more_documents.py
  tests/     test_flow.py       samples/  uploads/
```

## Options

* **Database** - SQLite by default; set `DATABASE_URL` for MySQL/PostgreSQL.
* **Gemini** - set `GEMINI_API_KEY` to fill fields the rules missed and write short cited answers (works offline without it).
* **FAISS / ChromaDB** - retrieval uses TF-IDF now; only `search()` in `backend/services/rag.py` needs replacing.

## Palette

Ink `#12263A` - Teal `#1F8A8A` (doctor) - Sage `#3A8F6B` (staff) - Slate-indigo `#4B5D8F` (admin) - Mint `#E6F4F1` - Coral `#D9694F` (alerts)

## Known limits (for your report)

* Rule-based extraction suits "Label: value" forms; other layouts need manual correction (the review step).
* OCR quality depends on scan quality; low-confidence fields are flagged.
* For real use: HTTPS, httpOnly cookies, a strong `SECRET_KEY`, rate limiting and encrypted file storage.

## Ask the records (search)

Search is strict: a passage is shown only if it contains every core word of the question (filler such as "readings" is ignored). Nothing "similar" is shown. Results are one card per document with the matching lines laid out as label and value, the matched words, and an Open document button.

Search models (dropdown): **Medical vocabulary** (default, adds abbreviations and synonyms such as BP, sugar, Hb), **Exact words**, and an optional **Semantic (MiniLM)** model that appears only when `sentence-transformers` is installed (it finds related meanings, so it can show related terms). The vocabulary list is `VOCABULARY` in `backend/services/rag.py`.

## Trained models (our own, offline)

MEDOCS ships three small models trained by us. They replace the two jobs that the optional Gemini API did, and nothing needs the internet.

| # | Model | Algorithm | Job in the app |
|---|-------|-----------|----------------|
| 1 | Document-type classifier | TF-IDF + logistic regression | Decides Lab Report / Prescription / Radiology ... when a file is uploaded |
| 2 | Field tagger | CRF (sklearn-crfsuite) | Reads name, age, gender, DOB, blood group, phone, address, UHID, doctor, date, subject, department from any layout |
| 3 | Answer model | Logistic-regression line ranker | In *Ask the records*, picks the exact lines that answer the question (shown in the Answer card with a confidence) |

The rule-based extractor still runs first. The trained models fill gaps and replace weak rule results. If the files in `models/` are missing, the app simply keeps the rule-based result.

**Re-train:** `python -m train.train_all` (about 1 minute). The script writes synthetic documents in 6 layouts, trains on layouts 1-4, tests on 2 layouts the models never saw, prints the table below, then fits the final models on all 6 layouts.

**Held-out results** (220 documents in 2 layouts never seen in training; trained on synthetic data, so treat these as a relative comparison, not real-world accuracy):

- Document type accuracy: rules 84%, trained 100%
- Answer model: right line ranked first 95%, 86% of answer lines recovered

| Field | Rules only | Trained tagger | Rules + trained (what the app does) |
|-------|-----------|----------------|------|
| full_name | 0% | 65% | 61% |
| age | 34% | 76% | 75% |
| gender | 0% | 91% | 91% |
| dob | 0% | 100% | 98% |
| blood_group | 0% | 79% | 78% |
| phone | 44% | 89% | 91% |
| address | 0% | 100% | 100% |
| doctor | 73% | 100% | 96% |
| department | 0% | 96% | 94% |
| doc_date | 32% | 80% | 89% |
| mrn | 0% | 100% | 100% |
| subject | 0% | 80% | 76% |
| **mean** | **15%** | **88%** | **88%** |

Why the rules score low here: the two held-out layouts (dotted-leader forms and packed `key=value;` lines) use labels the hand-written regexes do not know. On the normal "Label: value" layouts the rules are strong; the models add robustness on unfamiliar formats.

Limits: synthetic English documents only, no handwriting. Fields are always shown for human verification.
