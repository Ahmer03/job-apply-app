"""FastAPI backend for the Job Application Assistant web app."""

from __future__ import annotations

import datetime as dt
import io
import logging
import os
import re
import uuid
from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from ai import generate_application, get_ai_status
from cv import build_cv_pdf, build_cv_pdf_bytes
from cv_parser import normalize_profile_dict, parse_uploaded_cv
from gmail import DeliveryUncertainError, get_email_status, send_application_email
from storage import LOCK, StorageError, read_json, write_bytes, write_json

BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUTPUTS_DIR = BASE_DIR / "outputs"
PROFILE_PATH = DATA_DIR / "profile.json"
APPLICATIONS_PATH = DATA_DIR / "applications.json"

load_dotenv(BACKEND_DIR / ".env")

DATA_DIR.mkdir(parents=True, exist_ok=True)
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("applycraft")

ApplicationStatus = Literal["Applied", "Interview", "Rejected"]

app = FastAPI(title="Job Application Assistant API", version="1.0.0")

# Configure CORS for the React/Vite dev server
default_origins = "http://localhost:5173,http://127.0.0.1:5173"
allowed_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", default_origins).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


@app.exception_handler(StorageError)
def handle_storage_error(_request: Request, exc: StorageError) -> JSONResponse:
    return JSONResponse(status_code=500, content={"detail": str(exc)})


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _default_profile() -> dict[str, Any]:
    return {
        "name": "",
        "title": "",
        "email": "",
        "phone": "",
        "location": "",
        "photo_url": "",
        "links": [],
        "summary": "",
        "education": [],
        "experience": [],
        "projects": [],
        "skills": [],
        "certifications": [],
    }


def _read_profile() -> dict[str, Any]:
    profile = read_json(PROFILE_PATH, dict)
    return _default_profile() if profile is None else profile


def _write_profile(profile: dict[str, Any]) -> None:
    write_json(PROFILE_PATH, profile)


def _read_applications() -> list[dict[str, Any]]:
    return read_json(APPLICATIONS_PATH, list) or []


def _write_applications(applications: list[dict[str, Any]]) -> None:
    write_json(APPLICATIONS_PATH, applications)


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug[:50] or "company"


def _pdf_base_name(label: str, date_str: str) -> str:
    safe_date = re.sub(r"[^0-9-]", "", date_str) or dt.date.today().isoformat()
    return f"{_slugify(label)}-{safe_date}"


def _unique_pdf_filename(base_name: str) -> str:
    candidate = f"{base_name}.pdf"
    counter = 2
    while (OUTPUTS_DIR / candidate).exists():
        candidate = f"{base_name}-{counter}.pdf"
        counter += 1
    return candidate


def _delete_pdf(filename: str | None) -> None:
    """Remove a generated PDF. Best effort: Windows refuses while it is open in a viewer."""
    if not filename:
        return
    pdf_path = (OUTPUTS_DIR / Path(filename).name).resolve()
    if pdf_path.parent != OUTPUTS_DIR.resolve():
        return
    try:
        pdf_path.unlink(missing_ok=True)
    except OSError as exc:
        logger.warning("Could not delete %s: %s", pdf_path.name, exc)


def _store_application(
    application_id: str,
    base_name: str,
    pdf_bytes: bytes,
    fields: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Create a record, or update the unsent one with this id. Returns (record, previous).

    The previous PDF is left in place so that the caller can still roll back.
    """
    with LOCK:
        apps = _read_applications()
        index = next(
            (
                i
                for i, item in enumerate(apps)
                if application_id and item.get("id") == application_id and not item.get("email_sent")
            ),
            None,
        )
        previous = apps[index] if index is not None else None
        pdf_filename = _unique_pdf_filename(base_name)
        record = {
            "id": uuid.uuid4().hex[:12],
            "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            **(previous or {}),
            **fields,
            "pdf_filename": pdf_filename,
            "pdf_url": f"/api/pdf/{pdf_filename}",
        }
        if previous:
            # Keep a status that was changed on the History page
            record["status"] = previous.get("status", record["status"])
            apps[index] = record
        else:
            apps.append(record)
        write_bytes(OUTPUTS_DIR / pdf_filename, pdf_bytes)
        try:
            _write_applications(apps)
        except StorageError:
            _delete_pdf(pdf_filename)
            raise
    return record, previous


def _replace_application(app_id: str, replacement: dict[str, Any] | None) -> None:
    """Swap a stored record for another version, or remove it when replacement is None."""
    with LOCK:
        apps = _read_applications()
        index = next((i for i, item in enumerate(apps) if item.get("id") == app_id), None)
        if index is None:
            if replacement is None:
                return
            apps.append(replacement)
        elif replacement is None:
            del apps[index]
        else:
            apps[index] = replacement
        _write_applications(apps)


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------

class LinkItem(BaseModel):
    label: str = ""
    url: str = ""


class EducationItem(BaseModel):
    school: str = ""
    degree: str = ""
    dates: str = ""
    location: str = ""
    details: str = ""


class ExperienceItem(BaseModel):
    role: str = ""
    company: str = ""
    location: str = ""
    dates: str = ""
    bullets: list[str] = Field(default_factory=list)


class ProjectItem(BaseModel):
    name: str = ""
    tech: str = ""
    dates: str = ""
    link: str = ""
    bullets: list[str] = Field(default_factory=list)


class CertificationItem(BaseModel):
    name: str = ""
    issuer: str = ""
    date: str = ""
    url: str = ""


class ProfilePayload(BaseModel):
    name: str = ""
    title: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    photo_url: str = ""
    links: list[LinkItem] = Field(default_factory=list)
    summary: str = ""
    education: list[EducationItem] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    certifications: list[CertificationItem] = Field(default_factory=list)


class GenerateRequest(BaseModel):
    job_description: str = Field(..., min_length=10)
    hr_email: str = ""
    google_form_url: str = ""
    cv_profile: dict[str, Any] | None = None


class PreviewPdfRequest(BaseModel):
    company: str = "company"
    date: str = ""
    cv: dict[str, Any]


class SaveApplicationRequest(BaseModel):
    company: str = ""
    role: str = Field(..., min_length=1)
    date: str = ""
    hr_email: str = ""
    google_form_url: str = ""
    job_description: str = ""
    cv: dict[str, Any]
    email: dict[str, str]
    status: ApplicationStatus = "Applied"
    application_id: str = ""


class SendEmailRequest(BaseModel):
    company: str = ""
    role: str = Field(..., min_length=1)
    date: str = ""
    hr_email: str = ""
    google_form_url: str = ""
    job_description: str = ""
    cv: dict[str, Any]
    email: dict[str, str]
    application_id: str = ""


class CheckPdfRequest(BaseModel):
    cv: dict[str, Any]


class UpdateStatusRequest(BaseModel):
    status: ApplicationStatus


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health_check() -> dict[str, Any]:
    return {"status": "ok", "ai": get_ai_status(), "email": get_email_status()}


@app.get("/api/profile")
def get_profile() -> dict[str, Any]:
    return _read_profile()


@app.put("/api/profile")
def update_profile(payload: ProfilePayload) -> dict[str, Any]:
    data = payload.model_dump()
    data["skills"] = [s.strip() for s in data["skills"] if s.strip()]
    data["links"] = [l for l in data["links"] if l["url"].strip() or l["label"].strip()]
    _write_profile(data)
    return data


@app.post("/api/parse-cv")
async def parse_cv(file: UploadFile = File(...)) -> dict[str, Any]:
    try:
        content = await file.read()
        result = await parse_uploaded_cv(file.filename or "cv.pdf", content)
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Could not parse uploaded CV: {exc}",
        ) from exc


@app.post("/api/generate")
async def generate(payload: GenerateRequest) -> dict[str, Any]:
    if payload.cv_profile and isinstance(payload.cv_profile, dict):
        profile = payload.cv_profile
    else:
        profile = _read_profile()
    profile = normalize_profile_dict(profile)
    if not str(profile.get("name") or "").strip():
        raise HTTPException(
            status_code=400,
            detail="Please fill in your profile or upload a CV containing your name before generating.",
        )
    result = await generate_application(
        profile=profile,
        job_description=payload.job_description,
        hr_email=payload.hr_email,
        google_form_url=payload.google_form_url,
    )
    return result


@app.post("/api/preview-pdf")
def preview_pdf(payload: PreviewPdfRequest) -> StreamingResponse:
    pdf_bytes = build_cv_pdf_bytes(payload.cv)
    filename = f"{_pdf_base_name(payload.company, payload.date)}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/check-pdf")
def check_pdf(payload: CheckPdfRequest) -> dict[str, int]:
    """Report how many pages the CV needs, so the UI can warn before it is sent."""
    _, pages = build_cv_pdf(payload.cv)
    return {"pages": pages}


@app.get("/api/applications")
def list_applications() -> list[dict[str, Any]]:
    apps = _read_applications()
    apps.sort(key=lambda item: (item.get("created_at", ""), item.get("date", "")), reverse=True)
    return apps


@app.post("/api/applications")
def save_application(payload: SaveApplicationRequest) -> dict[str, Any]:
    date_str = payload.date.strip() or dt.date.today().isoformat()
    label_for_pdf = payload.company.strip() or payload.role.strip()
    record, previous = _store_application(
        payload.application_id,
        _pdf_base_name(label_for_pdf, date_str),
        build_cv_pdf_bytes(payload.cv),
        {
            "company": payload.company.strip() or "—",
            "role": payload.role.strip(),
            "date": date_str,
            "status": payload.status,
            "hr_email": payload.hr_email.strip(),
            "google_form_url": payload.google_form_url.strip(),
            "email": {
                "to": payload.email.get("to", "").strip(),
                "subject": payload.email.get("subject", "").strip(),
                "body": payload.email.get("body", "").strip(),
            },
            "cv": payload.cv,
            "job_description": payload.job_description,
        },
    )
    if previous:
        _delete_pdf(previous.get("pdf_filename"))
    return record


@app.post("/api/send-email")
def send_email_with_cv(payload: SendEmailRequest) -> dict[str, Any]:
    recipient = (payload.email.get("to") or payload.hr_email or "").strip()
    if not recipient or "@" not in recipient:
        raise HTTPException(
            status_code=400,
            detail="Please enter a valid recruiter email address before sending.",
        )

    subject = (payload.email.get("subject") or f"Application for {payload.role}").strip()
    body = (payload.email.get("body") or "").strip()
    date_str = payload.date.strip() or dt.date.today().isoformat()
    label_for_pdf = payload.company.strip() or payload.role.strip()
    base_name = _pdf_base_name(label_for_pdf, date_str)
    pdf_bytes = build_cv_pdf_bytes(payload.cv)

    # Save everything BEFORE sending. If storage is broken we find out while it is
    # still safe to retry, instead of after the recruiter already has the email.
    record, previous = _store_application(
        payload.application_id,
        base_name,
        pdf_bytes,
        {
            "company": payload.company.strip() or "—",
            "role": payload.role.strip(),
            "date": date_str,
            "status": "Applied",
            "email_sent": False,
            "email_status": "sending",
            "hr_email": recipient,
            "google_form_url": payload.google_form_url.strip(),
            "email": {"to": recipient, "subject": subject, "body": body},
            "cv": payload.cv,
            "job_description": payload.job_description,
        },
    )

    warning = ""
    delivery: dict[str, Any] | None = None
    try:
        delivery = send_application_email(
            to_email=recipient,
            subject=subject,
            body=body,
            attachment_bytes=pdf_bytes,
            attachment_filename=f"{base_name}.pdf",
        )
        record = {
            **record,
            "email_sent": True,
            "email_status": "sent",
            "sent_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        }
    except DeliveryUncertainError as exc:
        warning = str(exc)
        record = {**record, "email_status": "unconfirmed"}
    except Exception as exc:
        # Definitely not sent: put things back exactly as they were
        try:
            _replace_application(record["id"], previous)
            _delete_pdf(record["pdf_filename"])
        except StorageError as storage_exc:
            logger.error("Could not undo unsent application %s: %s", record["id"], storage_exc)
        if isinstance(exc, ValueError):
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if isinstance(exc, RuntimeError):
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        raise

    if previous:
        _delete_pdf(previous.get("pdf_filename"))
    try:
        _replace_application(record["id"], record)
    except StorageError as exc:
        # Never report this as a failed send, or the user would send it twice
        logger.error("Could not update application %s after sending: %s", record["id"], exc)
        if record["email_sent"]:
            warning = f"The email was sent, but History could not be updated: {exc}"

    return {
        "sent": record["email_sent"],
        "warning": warning,
        "delivery": delivery,
        "pdf_filename": record["pdf_filename"],
        "application": record,
    }


@app.patch("/api/applications/{app_id}")
def update_application_status(app_id: str, payload: UpdateStatusRequest) -> dict[str, Any]:
    with LOCK:
        apps = _read_applications()
        for item in apps:
            if item.get("id") == app_id:
                item["status"] = payload.status
                _write_applications(apps)
                return item
    raise HTTPException(status_code=404, detail="Application not found.")


@app.delete("/api/applications/{app_id}")
def delete_application(app_id: str) -> dict[str, str]:
    with LOCK:
        apps = _read_applications()
        target = next((item for item in apps if item.get("id") == app_id), None)
        if not target:
            raise HTTPException(status_code=404, detail="Application not found.")
        _write_applications([item for item in apps if item.get("id") != app_id])
    _delete_pdf(target.get("pdf_filename"))
    return {"deleted": app_id}


@app.get("/api/pdf/{filename}")
def download_pdf(filename: str) -> FileResponse:
    safe_name = Path(filename).name
    if safe_name != filename or not safe_name.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Invalid PDF filename.")
    target = (OUTPUTS_DIR / safe_name).resolve()
    if target.parent != OUTPUTS_DIR.resolve() or not target.exists():
        raise HTTPException(status_code=404, detail="PDF file not found.")
    return FileResponse(
        path=target,
        media_type="application/pdf",
        filename=safe_name,
        headers={"Content-Disposition": f'inline; filename="{safe_name}"'},
    )
