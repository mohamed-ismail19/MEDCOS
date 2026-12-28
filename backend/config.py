"""MEDOCS configuration. Reads environment variables (and an optional .env file)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


_load_dotenv()

APP_NAME = "MEDOCS"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'medocs.db'}")
SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-secret-change-me")
TOKEN_EXPIRE_MINUTES = int(os.getenv("TOKEN_EXPIRE_MINUTES", "480"))
ALGORITHM = "HS256"

UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)
FRONTEND_DIR = BASE_DIR / "frontend"
MAX_UPLOAD_MB = 15
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".txt"}

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
TESSERACT_CMD = os.getenv("TESSERACT_CMD", "")

# Roles
ROLE_ADMIN = "admin"
ROLE_DOCTOR = "doctor"
ROLE_STAFF = "staff"
ROLES = (ROLE_ADMIN, ROLE_DOCTOR, ROLE_STAFF)

# Document verification states
STATUS_PENDING = "pending"        # extracted, awaiting staff review
STATUS_SUBMITTED = "submitted"    # staff reviewed, awaiting doctor verification
STATUS_VERIFIED = "verified"      # doctor verified
STATUS_REJECTED = "rejected"      # doctor sent back
