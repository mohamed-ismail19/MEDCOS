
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
