"""Generate synthetic sample documents (PDF, scanned image, DOCX) for demos and tests.
Run:  python -m scripts.make_samples
"""
from pathlib import Path

from docx import Document as Docx
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUT = Path(__file__).resolve().parent.parent / "samples"

LAB = """CITY CARE HOSPITAL - LABORATORY REPORT
Patient Name: Ananya Sharma
Age/Sex: 34 / Female
Date of Birth: 14/03/1992
Blood Group: B+
Mobile: +91 98765 43210
Address: 12, Lake View Road, Coimbatore
UHID: MD-000001
Referred by: Dr. Meera Krishnan
Report Date: 18/11/2026

COMPLETE BLOOD COUNT (CBC)
Haemoglobin: 12.8 g/dL
WBC Count: 6,400 /cumm
Platelet Count: 2.4 lakh/cumm
Test results are for demonstration purposes only (synthetic data).
"""

SCAN = """GREEN VALLEY CLINIC
OPD CONSULTATION NOTE
Name: Rahul Verma
Age: 52 Years   Sex: Male
Date of Visit: 02-12-2026
Phone: 91234 56780
Consulting Doctor: Dr. Arjun Rao
Advice: Review after two weeks. Continue
medication advised earlier. Synthetic record.
"""


def pdf_sample():
    c = canvas.Canvas(str(OUT / "lab_report_ananya.pdf"), pagesize=A4)
    y = 800
    for line in LAB.splitlines():
        c.setFont("Helvetica-Bold" if line.isupper() else "Helvetica", 12)
        c.drawString(60, y, line)
        y -= 20
    c.save()


def scan_sample():
    """A noisy, slightly rotated image to simulate a phone scan - exercises OCR."""
    img = Image.new("RGB", (1000, 760), "white")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 30)
    except OSError:
        font = ImageFont.load_default()
    y = 50
    for line in SCAN.splitlines():
        d.text((60, y), line, fill=(30, 30, 30), font=font)
        y += 58
    img = img.rotate(0.8, expand=True, fillcolor="white").filter(ImageFilter.GaussianBlur(0.6))
    img.save(OUT / "consultation_scan_rahul.png")


def docx_sample():
    doc = Docx()
    doc.add_heading("Prescription", level=1)
    for k, v in [("Patient Name", "Meena Iyer"), ("Age", "41"), ("Gender", "Female"),
                 ("Date", "05/12/2026"), ("Doctor", "Dr. Meera Krishnan")]:
        doc.add_paragraph(f"{k}: {v}")
    doc.add_paragraph("Tablets: as advised earlier (synthetic data).")
    doc.save(OUT / "prescription_meena.docx")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    pdf_sample(); scan_sample(); docx_sample()
    print("Samples written to", OUT)
