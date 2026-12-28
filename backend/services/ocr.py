"""Text extraction from uploaded documents. Uses embedded text where possible, OCR otherwise."""
import io
from pathlib import Path

from ..config import TESSERACT_CMD

try:
    import pytesseract
    from PIL import Image, ImageOps
    if TESSERACT_CMD:
        pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD
    _OCR_OK = True
except Exception:  # pragma: no cover
    _OCR_OK = False

MIN_TEXT_CHARS = 40  # below this, a PDF page is treated as a scan and OCR'd


def _ocr_image(img: "Image.Image") -> str:
    if not _OCR_OK:
        return ""
    img = ImageOps.exif_transpose(img).convert("L")
    img = ImageOps.autocontrast(img)
    if max(img.size) < 1400:  # small images OCR better when upscaled
        scale = 1400 / max(img.size)
        img = img.resize((int(img.width * scale), int(img.height * scale)))
    try:
        return pytesseract.image_to_string(img, config="--psm 6")
    except Exception:
        return ""


def _read_pdf(path: Path) -> tuple[str, bool]:
    try:
        import pymupdf as fitz  # PyMuPDF >= 1.24.3
    except ImportError:  # older releases
        import fitz

    parts, ocr_used = [], False
    with fitz.open(path) as pdf:
        for page in pdf:
            text = page.get_text("text") or ""
            if len(text.strip()) < MIN_TEXT_CHARS:
                pix = page.get_pixmap(dpi=200)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                ocr_text = _ocr_image(img)
                if ocr_text.strip():
                    text, ocr_used = ocr_text, True
            parts.append(text)
    return "\n".join(parts), ocr_used


def _read_docx(path: Path) -> tuple[str, bool]:
    from docx import Document as Docx

    doc = Docx(str(path))
    lines = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                lines.append(": ".join(cells[:2]) if len(cells) == 2 else " | ".join(cells))
    return "\n".join(lines), False


def extract_text(path: Path) -> tuple[str, bool]:
    """Return (text, ocr_used)."""
    ext = path.suffix.lower()
    if ext == ".pdf":
        return _read_pdf(path)
    if ext == ".docx":
        return _read_docx(path)
    if ext == ".txt":
        return path.read_text(encoding="utf-8", errors="ignore"), False
    if ext in {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}:
        return _ocr_image(Image.open(path)), True
    return "", False
