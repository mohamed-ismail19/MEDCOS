"""MEDOCS - Smart Healthcare Document & Patient Record Assistant (synthetic data only)."""
from fastapi import FastAPI
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from .config import APP_NAME, FRONTEND_DIR
from .database import Base, engine
from .routers import admin, auth, documents, insights, patients, rag, timeline

Base.metadata.create_all(bind=engine)


def _seed_if_empty() -> None:
    """First run: create the demo accounts so the login pages work immediately."""
    from .database import SessionLocal
    from .models import User
    db = SessionLocal()
    try:
        empty = db.query(User).first() is None
    finally:
        db.close()
    if empty:
        from scripts.seed import main as seed
        seed()


_seed_if_empty()

app = FastAPI(title=f"{APP_NAME} API", version="1.0.0",
              description="Role-based healthcare document assistant with OCR auto-fill and verification workflow.")

app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(patients.router)
app.include_router(documents.router)
app.include_router(rag.router)
app.include_router(timeline.router)
app.include_router(insights.router)


@app.get("/api/health")
def health():
    return {"app": APP_NAME, "status": "ok"}


@app.get("/")
def home():
    return FileResponse(FRONTEND_DIR / "index.html")


# Serves /css, /js and the html pages (admin-login.html, doctor.html, ...)
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
