"""Builds synthetic patient documents (PDF, DOCX, scanned-looking PNG, TXT).
Used by the demo seed and by make_more_documents.py. All content is fictional demonstration data.
"""
import random
from datetime import date
from pathlib import Path

HOSPITAL = "CITY CARE HOSPITAL"
FOOTER = "Synthetic demonstration record - not real patient data."

TITLES = {
    "Lab Report": "LABORATORY REPORT",
    "Prescription": "PRESCRIPTION",
    "Consultation Note": "OUTPATIENT CONSULTATION NOTE",
    "Radiology Report": "RADIOLOGY REPORT",
    "Discharge Summary": "DISCHARGE SUMMARY",
    "Admission Form": "ADMISSION FORM",
    "Insurance / Billing": "INSURANCE CLAIM SUMMARY",
}
# label used for the document date, per type (the extractor understands all of these)
DATE_LABEL = {
    "Lab Report": "Report Date", "Prescription": "Date", "Consultation Note": "Date of Visit",
    "Radiology Report": "Report Date", "Discharge Summary": "Date of Discharge",
    "Admission Form": "Date of Admission", "Insurance / Billing": "Date",
}


def dmy(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def age_on(dob: date, ref: date) -> int:
    return ref.year - dob.year - ((ref.month, ref.day) < (dob.month, dob.day))


def compose(spec: dict, patient: dict, when: date, age_override: int | None = None,
            omit: tuple = ()) -> list[str]:
    """Return the text lines of one document. `omit` lists labels to leave out (to simulate missing data)."""
    dob = date.fromisoformat(patient["dob"])
    age = age_override if age_override is not None else age_on(dob, when)
    sex = patient["gender"]
    age_line = f"Age/Sex: {age} / {sex}" if "gender" not in omit else f"Age: {age} Years"

    head = [
        f"{HOSPITAL} - {TITLES[spec['type']]}",
        f"Department: {spec['department']}",
        f"Subject: {spec['subject']}",
        "",
        f"Patient Name: {patient['full_name']}",
        age_line,
        f"Date of Birth: {dmy(dob)}",
    ]
    if "blood_group" not in omit:
        head.append(f"Blood Group: {patient['blood_group']}")
    head += [f"Mobile: {patient['phone']}", f"Address: {patient['address']}", f"UHID: {patient['mrn']}"]
    if spec.get("doctor"):
        head.append(f"{'Referred by' if spec['type'] == 'Lab Report' else 'Doctor'}: {spec['doctor']}")
    head.append(f"{DATE_LABEL[spec['type']]}: {dmy(when)}")
    return head + [""] + list(spec["body"]) + ["", FOOTER]


# ---------------------------------------------------------------- renderers
def render_pdf(path: Path, lines: list[str]) -> None:
    from reportlab.lib.colors import HexColor, white
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(path), pagesize=A4)
    w, h = A4
    c.setFillColor(HexColor("#146b6b"))
    c.rect(0, h - 70, w, 70, stroke=0, fill=1)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 17)
    c.drawString(48, h - 42, lines[0])
    c.setFillColor(HexColor("#12263a"))
    y = h - 100
    for line in lines[1:]:
        if y < 60:
            c.showPage()
            y = h - 60
        bold = line.isupper() and len(line) > 3
        c.setFont("Helvetica-Bold" if bold else "Helvetica", 11)
        c.drawString(48, y, line)
        y -= 18
    c.setStrokeColor(HexColor("#cfdcdc"))
    c.line(48, 46, w - 48, 46)
    c.save()


def render_docx(path: Path, lines: list[str]) -> None:
    from docx import Document as Docx

    doc = Docx()
    doc.add_heading(lines[0], level=1)
    for line in lines[1:]:
        doc.add_paragraph(line)
    doc.save(str(path))


def _font(size: int):
    from PIL import ImageFont
    for name in ("DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "arial.ttf",
                 "Arial.ttf", "/Library/Fonts/Arial.ttf", "Helvetica.ttc"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def render_png(path: Path, lines: list[str], noisy: bool = True, seed: int = 3) -> None:
    """A scan-like image: slight rotation, blur and speckle. Exercises the OCR pipeline."""
    from PIL import Image, ImageDraw, ImageFilter

    rnd = random.Random(seed)
    size = 27
    img = Image.new("RGB", (1100, 110 + len(lines) * 40), (252, 251, 247))
    d = ImageDraw.Draw(img)
    f = _font(size)
    y = 36
    for line in lines:
        d.text((60, y), line, fill=(28, 28, 32), font=f)
        y += 40
    if noisy:
        for _ in range(900):
            x, yy = rnd.randrange(img.width), rnd.randrange(img.height)
            g = rnd.randrange(150, 215)
            d.point((x, yy), fill=(g, g, g))
        img = img.rotate(rnd.uniform(-1.2, 1.2), expand=True, fillcolor=(250, 249, 245))
        img = img.filter(ImageFilter.GaussianBlur(0.7))
    img.save(path)


def render_txt(path: Path, lines: list[str]) -> None:
    path.write_text("\n".join(lines), encoding="utf-8")


def render(path: Path, lines: list[str], seed: int = 3) -> Path:
    """Write `lines` in the format implied by the file extension. Falls back to .txt if a library is missing."""
    ext = path.suffix.lower()
    try:
        if ext == ".pdf":
            render_pdf(path, lines)
        elif ext == ".docx":
            render_docx(path, lines)
        elif ext == ".png":
            render_png(path, lines, seed=seed)
        else:
            render_txt(path, lines)
        return path
    except ImportError:
        fallback = path.with_suffix(".txt")
        render_txt(fallback, lines)
        return fallback
