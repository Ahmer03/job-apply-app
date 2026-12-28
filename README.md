# ApplyCraft — Job Application Assistant

A simple, local-first job application assistant built with **React + Vite + Tailwind CSS** and **Python + FastAPI**. All data lives in local JSON files and generated single-page ATS-friendly PDFs—no database server required.

## Folder Structure

```text
my-apply-app/
├── frontend/              # React + Vite + Tailwind CSS web app
├── backend/               # FastAPI server
│   ├── main.py            # API routes, CORS, file storage, PDF serving
│   ├── ai.py              # Tailors CV JSON & drafts email (strictly from profile.json)
│   ├── cv.py              # Generates clean, single-page, ATS-friendly PDFs
│   ├── gmail.py           # Placeholder for Stage 2 (Gmail drafts)
│   ├── form_filler.py     # Placeholder for Stage 2 (Google Form filling)
│   ├── requirements.txt
│   └── .env.example
├── data/
│   ├── profile.json       # Your personal profile details
│   └── applications.json  # Saved application records & status tracking
└── outputs/               # Generated CV PDFs (named company-date.pdf)
```

## Optional AI Setup (`.env`)

Copy `backend/.env.example` to `backend/.env` and add **either** a Gemini API key or an OpenAI API key:

```powershell
Copy-Item backend\.env.example backend\.env
```

Edit `backend/.env`:

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-2.5-flash
```

> If no API key is configured, the app still works in **Local mode**—it reorders your existing profile skills, experience bullets, and projects by keyword match against the job description and drafts a clean professional email without inventing anything.

## Setup & Installation

### 1. Back end (Python virtual environment)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Front end (Node.js / npm)

```powershell
cd frontend
npm install
```

## Running Both Servers

Open two terminals from the project root (`my-apply-app`).

**Terminal 1 — Back end (FastAPI on port 8000):**

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn main:app --reload --port 8000
```

**Terminal 2 — Front end (Vite on port 5173):**

```powershell
cd frontend
npm run dev
```

Then open **http://localhost:5173** in your browser.

- Interactive API docs: **http://127.0.0.1:8000/docs**
- Health check: **http://127.0.0.1:8000/api/health**

## Main Features

- **Profile page**: Portfolio-style display view and full edit form (name, title, email, phone, location, photo URL placeholder, links, summary, education, experience, projects, skills, certifications). Saves directly to `data/profile.json`.
- **New Application page**: Paste a job description, HR email, and Google Form link, then click **Generate**.
- **Result view**: Side-by-side editable tailored CV preview and drafted email. Download a live PDF preview, copy the email, or save the application to `outputs/<company>-<date>.pdf` and `data/applications.json`.
- **History page**: Searchable, filterable table of past applications with company, role, date, status dropdown (`Applied`, `Interview`, `Rejected`), saved email preview, and PDF link.
- **Dark mode**: Toggle between light and dark themes from the top navigation bar.

## Coming Next (Stage 2 Placeholders)

- `backend/gmail.py` — Gmail draft creation with CV attachment
- `backend/form_filler.py` — Automated Google Form pre-filling
