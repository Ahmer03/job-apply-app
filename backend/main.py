"""FastAPI backend for the Job Application Assistant web app."""

from __future__ import annotations

import datetime as dt
import io
import json
import os
import re
import uuid
from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from ai import generate_application, get_ai_status
from cv import build_cv_pdf_bytes, save_cv_pdf
from cv_parser import parse_uploaded_cv
from gmail import get_email_status, send_application_email

BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUTPUTS_DIR = BASE_DIR / "outputs"
PROFILE_PATH = DATA_DIR / "profile.json"
APPLICATIONS_PATH = DATA_DIR / "applications.json"

load_dotenv(BACKEND_DIR / ".env")

DATA_DIR.mkdir(parents=True, exist_ok=True)
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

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
)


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
    if not PROFILE_PATH.exists():
        profile = _default_profile()
        _write_profile(profile)
        return profile
    try:
        return json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return _default_profile()


def _write_profile(profile: dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PROFILE_PATH.write_text(
        json.dumps(profile, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _read_applications() -> list[dict[str, Any]]:
    if not APPLICATIONS_PATH.exists():
        _write_applications([])
        return []
    try:
        data = json.loads(APPLICATIONS_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        return []


def _write_applications(applications: list[dict[str, Any]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    APPLICATIONS_PATH.write_text(
        json.dumps(applications, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug[:50] or "company"


def _unique_pdf_filename(company: str, date_str: str) -> str:
    safe_company = _slugify(company)
    safe_date = re.sub(r"[^0-9-]", "", date_str) or dt.date.today().isoformat()
    base_name = f"{safe_company}-{safe_date}"
    candidate = f"{base_name}.pdf"
    counter = 2
    while (OUTPUTS_DIR / candidate).exists():
        candidate = f"{base_name}-{counter}.pdf"
        counter += 1
    return candidate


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


class SendEmailRequest(BaseModel):
    company: str = ""
    role: str = Field(..., min_length=1)
    date: str = ""
    hr_email: str = ""
    google_form_url: str = ""
    job_description: str = ""
    cv: dict[str, Any]
    email: dict[str, str]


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
    date_str = payload.date or dt.date.today().isoformat()
    filename = f"{_slugify(payload.company)}-{re.sub(r'[^0-9-]', '', date_str) or dt.date.today().isoformat()}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/applications")
def list_applications() -> list[dict[str, Any]]:
    apps = _read_applications()
    apps.sort(key=lambda item: (item.get("created_at", ""), item.get("date", "")), reverse=True)
    return apps


@app.post("/api/applications")
def save_application(payload: SaveApplicationRequest) -> dict[str, Any]:
    date_str = payload.date.strip() or dt.date.today().isoformat()
    label_for_pdf = payload.company.strip() or payload.role.strip()
    pdf_filename = _unique_pdf_filename(label_for_pdf, date_str)
    pdf_path = OUTPUTS_DIR / pdf_filename
    save_cv_pdf(payload.cv, pdf_path)

    record = {
        "id": uuid.uuid4().hex[:12],
        "company": payload.company.strip() or "—",
        "role": payload.role.strip(),
        "date": date_str,
        "status": payload.status,
        "hr_email": payload.hr_email.strip(),
        "google_form_url": payload.google_form_url.strip(),
        "pdf_filename": pdf_filename,
        "pdf_url": f"/api/pdf/{pdf_filename}",
        "email": {
            "to": payload.email.get("to", "").strip(),
            "subject": payload.email.get("subject", "").strip(),
            "body": payload.email.get("body", "").strip(),
        },
        "cv": payload.cv,
        "job_description": payload.job_description,
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    }

    apps = _read_applications()
    apps.append(record)
    _write_applications(apps)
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
    pdf_filename = _unique_pdf_filename(label_for_pdf, date_str)
    pdf_bytes = build_cv_pdf_bytes(payload.cv)

    try:
        send_result = send_application_email(
            to_email=recipient,
            subject=subject,
            body=body,
            attachment_bytes=pdf_bytes,
            attachment_filename=pdf_filename,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    # Save PDF and application record only after email succeeds
    pdf_path = OUTPUTS_DIR / pdf_filename
    pdf_path.write_bytes(pdf_bytes)

    sent_at = dt.datetime.now(dt.timezone.utc).isoformat()
    record = {
        "id": uuid.uuid4().hex[:12],
        "company": payload.company.strip() or "—",
        "role": payload.role.strip(),
        "date": date_str,
        "status": "Applied",
        "email_sent": True,
        "sent_at": sent_at,
        "hr_email": recipient,
        "google_form_url": payload.google_form_url.strip(),
        "pdf_filename": pdf_filename,
        "pdf_url": f"/api/pdf/{pdf_filename}",
        "email": {"to": recipient, "subject": subject, "body": body},
        "cv": payload.cv,
        "job_description": payload.job_description,
        "created_at": sent_at,
    }

    apps = _read_applications()
    apps.append(record)
    _write_applications(apps)

    return {
        "sent": True,
        "delivery": send_result,
        "pdf_filename": pdf_filename,
        "application": record,
    }


@app.patch("/api/applications/{app_id}")
def update_application_status(app_id: str, payload: UpdateStatusRequest) -> dict[str, Any]:
    apps = _read_applications()
    for item in apps:
        if item.get("id") == app_id:
            item["status"] = payload.status
            _write_applications(apps)
            return item
    raise HTTPException(status_code=404, detail="Application not found.")


@app.delete("/api/applications/{app_id}")
def delete_application(app_id: str) -> dict[str, str]:
    apps = _read_applications()
    target = next((item for item in apps if item.get("id") == app_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Application not found.")
    apps = [item for item in apps if item.get("id") != app_id]
    _write_applications(apps)
    pdf_name = target.get("pdf_filename")
    if pdf_name:
        pdf_path = (OUTPUTS_DIR / Path(pdf_name).name).resolve()
        if pdf_path.parent == OUTPUTS_DIR.resolve() and pdf_path.exists():
            pdf_path.unlink(missing_ok=True)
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
