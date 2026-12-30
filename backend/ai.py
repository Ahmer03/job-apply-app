"""AI tailoring module for Job Application Assistant.

Reads API credentials from backend/.env (supports Gemini or OpenAI).
Strictly grounded in data/profile.json: never invents skills, projects,
experience, education, certifications, or metrics. Reorders and rewords
only facts present in the user's profile to match the job description.

If no API key is configured, falls back to a deterministic local tailoring
engine that reorders existing profile items by keyword relevance.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import os
import re
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR / ".env")

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "for",
    "from", "has", "have", "in", "into", "is", "it", "its", "more", "not",
    "of", "on", "or", "our", "out", "that", "the", "their", "them", "this",
    "to", "we", "will", "with", "you", "your", "about", "all", "also", "any",
    "been", "both", "do", "does", "each", "get", "how", "if", "include",
    "including", "join", "like", "make", "may", "must", "need", "new", "one",
    "other", "over", "per", "plus", "role", "such", "team", "than", "they",
    "through", "up", "use", "using", "who", "work", "working", "years", "year",
    "experience", "ability", "strong", "looking", "seeking", "position", "job",
    "ideal", "candidate", "responsibilities", "requirements", "preferred",
    "qualifications", "bonus", "nice", "benefits", "salary", "apply", "please",
    "should", "would", "could", "well", "good", "great", "high", "level",
}


def get_ai_status() -> dict[str, Any]:
    """Return which LLM provider is currently configured in .env."""
    provider_pref = os.getenv("LLM_PROVIDER", "").strip().lower()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()

    if provider_pref == "gemini" and gemini_key:
        return {
            "configured": True,
            "provider": "gemini",
            "model": os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite",
        }
    if provider_pref == "openai" and openai_key:
        return {
            "configured": True,
            "provider": "openai",
            "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini",
        }
    if gemini_key:
        return {
            "configured": True,
            "provider": "gemini",
            "model": os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite",
        }
    if openai_key:
        return {
            "configured": True,
            "provider": "openai",
            "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini",
        }
    return {"configured": False, "provider": "local", "model": "keyword-matcher"}


RECRUITER_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
GOOGLE_FORM_RE = re.compile(r"https?://(?:forms\.gle/[A-Za-z0-9_-]+|docs\.google\.com/forms/[^\s)>\]]+)", re.I)

HIRING_PREFIX_RE = re.compile(
    r"^(?:we['’]re\s+hiring|we\s+are\s+hiring|now\s+hiring|urgently\s+hiring|hiring\s+alert|hiring|job\s+opening|open\s+position|vacancy|career\s+opportunity|position\s+available)$",
    re.I,
)

TECH_TERMS = [
    # Software & Web
    "python", "javascript", "typescript", "react", "node.js", "nodejs", "express",
    "fastapi", "django", "flask", "java", "go", "golang", "c++", "c#", "sql",
    "postgresql", "postgres", "mysql", "mongodb", "redis", "html", "css", "tailwind", "vite",
    # DevOps & Cloud
    "docker", "docker compose", "kubernetes", "k8s", "terraform", "ansible", "jenkins",
    "github actions", "gitlab ci", "ci/cd", "cicd", "aws", "azure", "gcp", "ec2", "s3",
    "nginx", "pm2", "linux", "ubuntu", "alpine", "bash", "shell", "git", "github", "ghcr",
    "prometheus", "grafana", "helm", "argocd", "datadog", "sentry", "secrets management",
    "healthchecks", "multi-stage", "containerization",
    # APIs & QA
    "rest", "graphql", "swagger", "postman", "mqtt", "mqttx", "jira", "jest", "eslint",
    "pytest", "selenium", "cypress", "playwright", "qa", "regression testing",
    "functional testing", "api testing", "uat",
    # IT Support & Systems Administration
    "windows", "windows server", "microsoft 365", "office 365", "m365", "active directory",
    "azure ad", "entra id", "intune", "server administration", "it infrastructure",
    "troubleshooting", "hardware", "software", "network troubleshooting", "networking",
    "dns", "dhcp", "vpn", "tcp/ip", "firewall", "helpdesk", "service desk", "ticketing",
    "remote support", "powershell", "vmware", "hyper-v", "it support",
]


# Terms that are also everyday English words. They only count when the context is technical.
_LIST_BEFORE = r"(?:[,/;|(+&•]\s*|\b(?:and|or|with|in|using|of|like)\s+)"
_LIST_AFTER = r"(?=\s*[,/;|)+&•])"
_TECH_NOUN_AFTER = r"(?=\s+(?:developer|engineer|programming|language|services?|microservices|backend|framework|apis?)\b)"


def _ambiguous_term_re(word: str, not_followed_by: str = "") -> str:
    """Capitalised word that is alone on its line, in a list, or before a technical noun."""
    w = rf"(?<![A-Za-z0-9-]){word}(?![A-Za-z0-9-]){not_followed_by}"
    return rf"(?:{_LIST_BEFORE}{w}|{w}{_LIST_AFTER}|{w}{_TECH_NOUN_AFTER}|(?m:^\W*{w}\W*$))"


AMBIGUOUS_TERMS = {
    "go": re.compile(_ambiguous_term_re("Go", r"(?!\s+(?:to|the|above|beyond|further|live|for)\b)")),
    "rest": re.compile(
        r"(?<![A-Za-z0-9])(?:REST(?![A-Za-z0-9])|(?i:restful\b|rest\s+(?:apis?|services?|endpoints?)\b))"
    ),
    "express": re.compile(rf"(?i:\bexpress\.?js\b)|(?<!American ){_ambiguous_term_re('Express')}"),
    "shell": re.compile(rf"(?i:\bshell[\s-]+script)|(?i:\b(?:bash|unix|linux)\W+(?:and\s+)?shell\b)|{_ambiguous_term_re('[Ss]hell')}"),
}


def _mentions_term(term: str, text: str) -> bool:
    """Whole-word, case-insensitive search that ignores everyday uses of ambiguous words."""
    low = term.strip().lower()
    if low in AMBIGUOUS_TERMS:
        return bool(AMBIGUOUS_TERMS[low].search(text))
    return bool(re.search(r"(?<![a-z0-9])" + re.escape(low) + r"(?![a-z0-9])", text.lower()))


def _extract_recruiter_email(text: str) -> str:
    """Return the most likely HR/recruiter email found inside a job description."""
    matches = RECRUITER_EMAIL_RE.findall(text or "")
    if not matches:
        return ""
    priority_prefixes = ("hr@", "career", "recruit", "talent", "hiring", "jobs@", "apply@", "people@")
    for email in matches:
        low = email.lower()
        if low.startswith(priority_prefixes):
            return email
    return matches[0]


def _extract_google_form_url(text: str) -> str:
    m = GOOGLE_FORM_RE.search(text or "")
    return m.group(0).rstrip(".,;)") if m else ""


def _compute_ats_match(cv: dict[str, Any], job_description: str) -> dict[str, Any]:
    """Compute a transparent, honest ATS keyword match score between CV and JD."""
    jd_text = job_description or ""
    cv_text = " \n".join([
        str(cv.get("title", "")),
        str(cv.get("summary", "")),
        ", ".join(["", *(str(s) for s in cv.get("skills", [])), ""]),
        " ".join(
            " ".join([str(e.get("role", "")), " ".join(str(b) for b in e.get("bullets", []))])
            for e in cv.get("experience", [])
        ),
        " ".join(
            " ".join([str(p.get("name", "")), str(p.get("tech", "")), " ".join(str(b) for b in p.get("bullets", []))])
            for p in cv.get("projects", [])
        ),
    ])
    cv_blob = cv_text.lower()

    # Check known tech/skill terms appearing in the JD
    jd_terms: list[str] = []
    seen: set[str] = set()
    for term in TECH_TERMS:
        if term not in seen and _mentions_term(term, jd_text):
            seen.add(term)
            jd_terms.append(term)

    # Also include candidate's own skills if mentioned verbatim in the JD
    for skill in cv.get("skills", []):
        s_clean = str(skill).strip()
        s_low = s_clean.lower()
        if s_low and s_low not in seen and _mentions_term(s_low, jd_text):
            seen.add(s_low)
            jd_terms.append(s_clean)

    if not jd_terms:
        # Scoring ordinary words would be meaningless, so report that there is no score
        return {"score": None, "matched": [], "missing": []}

    matched = [t for t in jd_terms if _mentions_term(t, cv_text)]
    missing = [t for t in jd_terms if t not in matched]
    score = int(round((len(matched) / len(jd_terms)) * 100))
    return {"score": score, "matched": matched[:16], "missing": missing[:10]}


def _extract_tokens(text: str) -> set[str]:
    words = re.findall(r"[A-Za-z0-9][A-Za-z0-9+#./-]*", text.lower())
    return {w.strip(".,;:!?()[]{}") for w in words if len(w) > 1 and w not in STOPWORDS}


def _is_hiring_banner(text: str) -> bool:
    cleaned = re.sub(r"[^A-Za-z'’\s]", "", text or "").strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return bool(HIRING_PREFIX_RE.match(cleaned))


def _looks_like_role_title(text: str) -> bool:
    role_words = (
        r"\b(?:engineer|developer|intern|analyst|manager|administrator|admin|specialist|"
        r"architect|designer|tester|qa|support|technician|consultant|lead|associate|"
        r"coordinator|officer|executive|representative|scientist|devops|sre)\b"
    )
    return bool(re.search(role_words, text or "", re.I))


def _is_plausible_role(text: str) -> bool:
    """A job title, as opposed to a headline like 'Ready to start your DevOps journey?'."""
    return (
        _looks_like_role_title(text)
        and len(text.split()) <= 9
        and not re.search(r"[?!]", text)
        and not re.search(r"\b(?:you|your|we|our|us|are|is|join|start|ready|looking|hiring|apply)\b", text, re.I)
    )


def _strip_symbols(line: str) -> str:
    """Drop emoji and other decoration around a line."""
    return re.sub(r"[\U0001F000-\U0001FAFF\u2190-\u21FF\u2300-\u27BF\u2B00-\u2BFF\uFE0F\u200D]+", " ", line).strip()


# A full stop only belongs to a name when a letter follows it ("Node.js"), not at a sentence end
CAPITALISED_NAME = r"[A-Z](?:[A-Za-z0-9&'’\-]|\.(?=\w))*(?:[ ]+(?:[A-Z](?:[A-Za-z0-9&'’\-]|\.(?=\w))*|&|of|and(?=[ ]+[A-Z]))){0,4}"
HIRING_SENTENCE_RE = re.compile(
    r"(?i:\b(?:hiring|looking[ ]+for|seeking|searching[ ]+for|in[ ]+need[ ]+of|opening[ ]+for|position[ ]+of|role[ ]+of))"
    r"[ ]*:?[ ]+(?i:(?:an?|our[ ]+next|the)[ ]+)?(?:[a-z][a-z\-]*,?[ ]+){0,4}"
    r"(?P<role>[A-Z](?:[A-Za-z0-9/+#&\-]|\.(?=\w))*(?:[ ]+(?:[A-Z](?:[A-Za-z0-9/+#&\-]|\.(?=\w))*|&|of)){0,6})"
    rf"(?:[ ]*\([^)\n]*\))?(?:[ ]+(?:at|@)[ ]+(?P<company>{CAPITALISED_NAME}))?"
)
SUBJECT_RE = re.compile(
    r"\bsubject(?:[ ]+line)?\b[^\"“”\n]{0,25}[\"“”](?P<subject>[^\"“”\n]{3,150})[\"“”]", re.I
)


def _extract_requested_subject(job_description: str, name: str) -> str:
    """Return the email subject the employer asked for, or '' if there is none we can fill in."""
    m = SUBJECT_RE.search(job_description or "")
    if not m:
        return ""
    subject = re.sub(
        r"[\[<({]?\b(?:your|full|applicant|candidate)(?:[ ]+full)?[ ]+name\b[\]>)}]?",
        lambda _m: name, m.group("subject"), flags=re.I,
    ).strip(" .,")
    # Other placeholders, such as [Position], cannot be filled in reliably
    return "" if re.search(r"[\[\]<>{}]", subject) else subject


def _extract_company_and_role(job_description: str) -> tuple[str, str]:
    """Extract job title and company name from a JD without guessing missing companies."""
    lines = [ln for ln in (_strip_symbols(raw) for raw in job_description.splitlines()) if ln]
    company = ""
    role = ""

    # 1. Explicit "Company:" or "Role:" / "Position:" / "Title:" labels
    for line in lines[:25]:
        m_comp = re.match(r"^(?:company|organization|employer)\s*[:\-]\s*(.+)$", line, re.I)
        if m_comp:
            company = m_comp.group(1).strip(" .,|–—-")
        m_role = re.match(r"^(?:role|position|job title|title)\s*[:\-]\s*(.+)$", line, re.I)
        if m_role:
            role = m_role.group(1).strip(" .,|–—-")

    # 2. First line parsing (ignoring banners like "We're Hiring", "Now Hiring", etc.)
    if lines and (not role or not company):
        first = lines[0].split(". ")[0].strip()
        if " | " in first or " - " in first or " — " in first or " – " in first:
            parts = [p.strip(" .,:-–—") for p in re.split(r"\s+(?:\||-|—|–)\s+", first) if p.strip()]
            meaningful = [p for p in parts if not _is_hiring_banner(p)]
            if len(meaningful) == 1:
                if not role and _is_plausible_role(meaningful[0]):
                    role = meaningful[0]
            elif len(meaningful) >= 2:
                a, b = meaningful[0], meaningful[1]
                if not role and _is_plausible_role(a):
                    role = a
                # Only treat second part as a company if it does NOT look like another role title
                if not company and not _looks_like_role_title(b) and len(b) <= 50:
                    company = b
        elif " at " in first.lower() or " @ " in first:
            m_at = re.match(r"^(.{3,60}?)\s+(?:at|@)\s+([A-Za-z0-9&.'\- ]{2,50})$", first, re.I)
            if m_at:
                left_part = m_at.group(1).strip()
                right_part = m_at.group(2).strip(" -|.,")
                if not role and _is_plausible_role(left_part):
                    role = left_part
                if not company and not _looks_like_role_title(right_part):
                    company = right_part
        elif not role and len(first) <= 75 and _is_plausible_role(first):
            role = first

    # 3. Hiring sentence, e.g. "We're hiring a DevOps Engineer (0-1 year) at Xavor Corporation"
    for m in HIRING_SENTENCE_RE.finditer("\n".join(lines)):
        candidate_role = m.group("role").strip(" .,-")
        if not _is_plausible_role(candidate_role):
            continue
        if not role:
            role = candidate_role
        if not company and m.group("company") and not _looks_like_role_title(m.group("company")):
            company = m.group("company").strip(" .,-")
        break

    # The subject line an employer asks for usually starts with the job title
    if not role:
        for part in re.split(r"\s+[-–—|]\s+|:\s*", _extract_requested_subject(job_description, "")):
            if _is_plausible_role(part.strip()):
                role = part.strip()
                break

    # 4. Strict body patterns for company (ONLY when clearly named — never guess!)
    if not company:
        patterns = [
            r"(?:^|\n)\s*About\s+([A-Z][A-Za-z0-9&.'\-]+(?:\s+[A-Z][A-Za-z0-9&.'\-]+){0,3})\s*[:\n]",
            r"(?:^|\n)\s*Join\s+([A-Z][A-Za-z0-9&.'\-]+(?:\s+[A-Z][A-Za-z0-9&.'\-]+){0,3})(?:\s+(?:as|in|to|and)\b|[!.,\n])",
            r"([A-Z][A-Za-z0-9&.'\-]+(?:\s+[A-Z][A-Za-z0-9&.'\-]+){0,2})\s+is\s+(?:hiring|looking\s+for|seeking)",
        ]
        bad_companies = {
            "the role", "our team", "us", "the team", "we", "this role", "our company",
            "the company", "our organization", "you", "your career", "it", "the position",
            "apply now", "we're hiring", "were hiring", "the next step",
        }
        for pat in patterns:
            m = re.search(pat, job_description)
            if m:
                candidate = m.group(1).strip(" .,:-–—")
                if (
                    candidate.lower() not in bad_companies
                    and not _is_hiring_banner(candidate)
                    and not _looks_like_role_title(candidate)
                ):
                    company = candidate
                    break

    return company[:60].strip(), (role[:80].strip() or "Target Role")


def _score_text(text: str, jd_tokens: set[str]) -> int:
    tokens = _extract_tokens(text)
    overlap = tokens & jd_tokens
    return len(overlap)


def _display_name(name: str) -> str:
    """CVs often shout the name; in an email 'JANE DOE' reads better as 'Jane Doe'."""
    return name.title() if name.isupper() else name


EMAIL_GREETING = "Dear Hiring Team,"


def _format_email(paragraphs: list[str], cv: dict[str, Any]) -> str:
    """Lay out an email: greeting, spaced paragraphs, sign-off and contact details."""
    contact = " | ".join(p for p in (cv.get("phone"), cv.get("email")) if p)
    links = [
        str(l.get("url") or "") for l in cv.get("links", [])
        if re.search(r"linkedin\.com/in/|github\.com/[^/]+/?$", str(l.get("url") or ""), re.I)
    ]
    signature = [_display_name(cv.get("name") or "Applicant"), contact, *links[:2]]
    return "\n\n".join([
        EMAIL_GREETING,
        *paragraphs,
        "Kind regards,\n" + "\n".join(line for line in signature if line),
    ])


GREETING_RE = re.compile(r"^(?:dear|hello|hi|greetings)\b[^,\n]{0,60}[,:]?$", re.I)
SIGN_OFF_RE = re.compile(
    r"^(?:(?:kind|best|warm|warmest)?\s*regards|sincerely|yours (?:sincerely|faithfully|truly)|best|respectfully)\b[ ,.]*(?:\n|$)",
    re.I,
)


def _build_ai_email(gen_email: dict[str, Any], cv: dict[str, Any]) -> str:
    """Assemble the AI's paragraphs. Returns '' when it wrote nothing usable."""
    raw = gen_email.get("paragraphs")
    if not isinstance(raw, list):
        raw = re.split(r"\n\s*\n", str(gen_email.get("body") or ""))
    paragraphs: list[str] = []
    for item in raw:
        text = str(item).strip()
        if SIGN_OFF_RE.match(text):
            break  # the app adds its own sign-off
        text = re.sub(r"\s+", " ", text)
        if text and not GREETING_RE.match(text):
            paragraphs.append(text)
    if not paragraphs:
        return ""
    return _format_email(paragraphs, cv)


def _tailor_locally(
    profile: dict[str, Any],
    job_description: str,
    hr_email: str,
    google_form_url: str,
) -> dict[str, Any]:
    """Deterministic fallback that ONLY reorders/selects real profile items."""
    company, role = _extract_company_and_role(job_description)
    jd_tokens = _extract_tokens(job_description)

    # Sort skills: exact JD substring matches first, then token overlap, preserving original order as tie-breaker
    raw_skills = [str(s).strip() for s in profile.get("skills", []) if str(s).strip()]

    def skill_matches_jd(skill: str) -> bool:
        s_low = skill.lower()
        if _mentions_term(s_low, job_description):
            return True
        # Handle parenthetical skills like "Linux (Alpine and Ubuntu)" -> check base name "linux"
        base = re.sub(r"\s*\([^)]*\)\s*", "", s_low).strip()
        if len(base) >= 2 and _mentions_term(base, job_description):
            return True
        return False

    def skill_rank(item: tuple[int, str]) -> tuple[int, int, int]:
        idx, skill = item
        exact = 1 if skill_matches_jd(skill) else 0
        overlap = _score_text(skill, jd_tokens)
        return (-exact, -overlap, idx)

    ordered_skills = [s for _, s in sorted(enumerate(raw_skills), key=skill_rank)]
    matched_skills = [s for s in ordered_skills if skill_matches_jd(s)]

    # Reorder bullets inside each experience entry by relevance to JD
    tailored_experience = []
    for exp in profile.get("experience", []):
        bullets = [str(b).strip() for b in exp.get("bullets", []) if str(b).strip()]
        ranked_bullets = [
            b for _, b in sorted(
                enumerate(bullets),
                key=lambda item: (-_score_text(item[1], jd_tokens), item[0]),
            )
        ]
        tailored_experience.append({
            "role": str(exp.get("role", "")).strip(),
            "company": str(exp.get("company", "")).strip(),
            "location": str(exp.get("location", "")).strip(),
            "dates": str(exp.get("dates", "")).strip(),
            "bullets": ranked_bullets,
        })

    # Reorder projects and their bullets by relevance to JD
    raw_projects = profile.get("projects", [])
    ranked_projects = []
    for idx, proj in enumerate(raw_projects):
        blob = " ".join([
            str(proj.get("name", "")),
            str(proj.get("tech", "")),
            " ".join(str(b) for b in proj.get("bullets", [])),
        ])
        ranked_projects.append((-_score_text(blob, jd_tokens), idx, proj))
    ranked_projects.sort(key=lambda item: (item[0], item[1]))

    tailored_projects = []
    for _, _, proj in ranked_projects:
        bullets = [str(b).strip() for b in proj.get("bullets", []) if str(b).strip()]
        ordered_bullets = [
            b for _, b in sorted(
                enumerate(bullets),
                key=lambda item: (-_score_text(item[1], jd_tokens), item[0]),
            )
        ]
        tailored_projects.append({
            "name": str(proj.get("name", "")).strip(),
            "tech": str(proj.get("tech", "")).strip(),
            "dates": str(proj.get("dates", "")).strip(),
            "link": str(proj.get("link", "")).strip(),
            "bullets": ordered_bullets,
        })

    base_summary = str(profile.get("summary", "")).strip()
    if matched_skills:
        top_match_str = ", ".join(matched_skills[:5])
        summary_addition = f" Directly aligned with the {role} role through hands-on experience with {top_match_str}."
        summary = f"{base_summary}{summary_addition}" if base_summary else summary_addition.strip()
    else:
        summary = base_summary

    cv = {
        "name": str(profile.get("name", "")).strip(),
        "title": str(profile.get("title", "")).strip() or role,
        "email": str(profile.get("email", "")).strip(),
        "phone": str(profile.get("phone", "")).strip(),
        "location": str(profile.get("location", "")).strip(),
        "links": [
            {"label": str(l.get("label", "")).strip(), "url": str(l.get("url", "")).strip()}
            for l in profile.get("links", [])
            if str(l.get("url", "")).strip()
        ],
        "summary": summary,
        "skills": ordered_skills,
        "experience": tailored_experience,
        "projects": tailored_projects,
        "education": [
            {
                "school": str(e.get("school", "")).strip(),
                "degree": str(e.get("degree", "")).strip(),
                "dates": str(e.get("dates", "")).strip(),
                "location": str(e.get("location", "")).strip(),
                "details": str(e.get("details", "")).strip(),
            }
            for e in profile.get("education", [])
        ],
        "certifications": [
            {
                "name": str(c.get("name", "")).strip(),
                "issuer": str(c.get("issuer", "")).strip(),
                "date": str(c.get("date", "")).strip(),
                "url": str(c.get("url", "")).strip(),
            }
            for c in profile.get("certifications", [])
        ],
    }

    name = _display_name(cv["name"]) or "Applicant"
    skill_phrase = (
        f"my hands-on experience with {', '.join(matched_skills[:4])}"
        if matched_skills
        else "my technical experience"
    )
    latest_exp = tailored_experience[0] if tailored_experience else None
    exp_line = (
        f"Most recently, I worked as {latest_exp['role']} at {latest_exp['company']}."
        if latest_exp and latest_exp.get("role") and latest_exp.get("company")
        else ""
    )
    form_line = (
        f" I have also noted the application form ({google_form_url}) and will complete it as well."
        if google_form_url.strip()
        else ""
    )

    # Do NOT mention a company name when none was stated in the job description
    if company:
        opening = f"I am writing to apply for the {role} position at {company}."
        closing_target = company
    else:
        opening = f"I am writing to apply for the {role} position."
        closing_target = "your team"

    email_body = _format_email(
        [
            f"{opening} With {skill_phrase}, I believe I would be a good fit for this role."
            f"{(' ' + exp_line) if exp_line else ''}",
            f"I have attached my CV and would welcome the opportunity to discuss how I can contribute to {closing_target}."
            f"{form_line}",
            "Thank you for your time and consideration.",
        ],
        cv,
    )

    return {
        "company": company,
        "role": role,
        "date": dt.date.today().isoformat(),
        "cv": cv,
        "email": {
            "to": hr_email.strip(),
            "subject": _extract_requested_subject(job_description, name) or f"Application for {role} - {name}",
            "body": email_body,
        },
        "mode": "local",
        "notice": (
            "No AI API key found in backend/.env, so your CV was tailored locally by "
            "reordering existing profile items to match job keywords. Add GEMINI_API_KEY "
            "or OPENAI_API_KEY to backend/.env for AI-powered rewording."
        ),
    }


def _build_llm_prompt(
    profile: dict[str, Any],
    job_description: str,
    hr_email: str,
    google_form_url: str,
) -> tuple[str, str]:
    system_prompt = (
        "You are an expert, strictly honest career assistant that tailors a candidate's CV "
        "and writes a concise professional job application email.\n"
        "CRITICAL RULES:\n"
        "1. ONLY use skills, projects, experience, employers, roles, dates, metrics, education, "
        "and certifications that explicitly exist in the provided PROFILE JSON.\n"
        "2. NEVER invent, fabricate, extrapolate, or add any skill, tool, technology, employer, "
        "project, credential, degree, date, or numeric metric that is not in the PROFILE JSON.\n"
        "3. You MAY reword and reorder existing summary text, skills, experience bullets, and "
        "project bullets to emphasize relevance to the JOB DESCRIPTION.\n"
        "4. Every item in cv.skills MUST be copied verbatim from profile.skills.\n"
        "5. Keep experience companies/roles/dates and education/certifications faithful to the profile.\n"
        "6. Keep the CV concise enough to fit cleanly on a single page.\n"
        "7. Write the application email as a capable person would write to a busy recruiter:\n"
        "   - Exactly 3 short paragraphs, 80-130 words in total, in plain and natural English.\n"
        "   - Paragraph 1 (1-2 sentences): the role, the company if known, and the candidate's current "
        "role or strongest qualification.\n"
        "   - Paragraph 2 (2-3 sentences): the 2 or 3 facts from the PROFILE that matter most for this "
        "job. Say what the candidate did, do not list every duty or tool.\n"
        "   - Paragraph 3 (1-2 sentences): say the CV is attached and invite a conversation.\n"
        "   - Do not use stock phrases such as 'I am writing to express', 'strong interest', 'I am "
        "confident', 'solid background', 'proven track record', 'passionate', 'hands-on', 'aligns with' or "
        "'my daily responsibilities include'.\n"
        "   - Never claim experience the PROFILE does not show, and do not point out gaps.\n"
        "   - Do not put the greeting, sign-off, name or contact details in the paragraphs. The app adds them.\n"
        "8. Return ONLY valid JSON matching the exact schema requested, with no markdown fences."
    )

    user_prompt = json.dumps(
        {
            "task": "Tailor the candidate CV and draft a short professional email for this job.",
            "profile": profile,
            "job_description": job_description,
            "hr_email": hr_email,
            "google_form_url": google_form_url,
            "required_json_schema": {
                "company": "string (company name explicitly stated in job_description, or empty string \"\" if not mentioned)",
                "role": "string (exact job title from job_description, never 'We are hiring')",
                "cv": {
                    "name": "string (exact from profile)",
                    "title": "string (profile title or closely aligned phrasing)",
                    "summary": "string (2-3 tailored sentences using ONLY profile facts)",
                    "skills": ["subset/reordered strings copied verbatim from profile.skills"],
                    "experience": [
                        {
                            "role": "string (exact from profile)",
                            "company": "string (exact from profile)",
                            "location": "string (exact from profile)",
                            "dates": "string (exact from profile)",
                            "bullets": ["reworded/reordered bullets grounded strictly in profile"],
                        }
                    ],
                    "projects": [
                        {
                            "name": "string (exact from profile)",
                            "tech": "string (exact from profile)",
                            "dates": "string (exact from profile)",
                            "link": "string (exact from profile)",
                            "bullets": ["reworded/reordered bullets grounded strictly in profile"],
                        }
                    ],
                    "education": [
                        {
                            "school": "string",
                            "degree": "string",
                            "dates": "string",
                            "location": "string",
                            "details": "string",
                        }
                    ],
                    "certifications": [
                        {"name": "string", "issuer": "string", "date": "string", "url": "string"}
                    ],
                },
                "email": {
                    "subject": "string (concise professional subject line)",
                    "paragraphs": ["string (one paragraph of the email)"],
                },
            },
        },
        ensure_ascii=False,
    )
    return system_prompt, user_prompt


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(text[start : end + 1])
        raise


def _match_entries(
    generated: Any,
    originals: list[dict[str, Any]],
    key_fields: tuple[str, ...],
) -> tuple[list[tuple[dict[str, Any], list[str]]], list[dict[str, Any]]]:
    """Pair AI-written entries with the profile entries they came from.

    Returns ([(original, bullets)], originals the AI left out). Entries that match
    nothing in the profile are discarded. Two stints with the same employer and role
    are told apart by their dates.
    """
    def key(entry: dict[str, Any]) -> tuple[str, ...]:
        return tuple(str(entry.get(f) or "").strip().lower() for f in key_fields)

    remaining = list(originals)
    pairs: list[tuple[dict[str, Any], list[str]]] = []
    for entry in generated if isinstance(generated, list) else []:
        if not isinstance(entry, dict):
            continue
        candidates = [o for o in remaining if key(o) == key(entry)]
        if not candidates:
            continue
        dates = str(entry.get("dates") or "").strip().lower()
        original = next(
            (o for o in candidates if str(o.get("dates") or "").strip().lower() == dates),
            candidates[0],
        )
        remaining = [o for o in remaining if o is not original]
        raw_bullets = entry.get("bullets")
        bullets = _clean_bullets(raw_bullets if isinstance(raw_bullets, list) else [])
        pairs.append((original, bullets or _clean_bullets(original.get("bullets"))))
    if not pairs:
        return [(o, _clean_bullets(o.get("bullets"))) for o in originals], []
    return pairs, remaining


def _clean_bullets(bullets: Any) -> list[str]:
    return [str(b).strip() for b in (bullets or []) if str(b).strip()]


# Different spellings of the same thing, so that rewording is not reported as invention
TERM_ALIASES = [
    {"kubernetes", "k8s"}, {"postgresql", "postgres"}, {"node.js", "nodejs"}, {"go", "golang"},
    {"ci/cd", "cicd"}, {"microsoft 365", "office 365", "m365"}, {"azure ad", "entra id"},
    {"helpdesk", "service desk"}, {"bash", "shell"}, {"docker", "containerization"},
]
GENERIC_TERMS = {
    "software", "hardware", "troubleshooting", "networking", "it support", "it infrastructure",
    "qa", "ticketing",
}
NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*")


def _flatten_text(value: Any) -> str:
    if isinstance(value, dict):
        return " \n".join(_flatten_text(v) for v in value.values())
    if isinstance(value, list):
        return ", ".join(["", *(_flatten_text(v) for v in value), ""])
    return str(value or "")


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in NUMBER_RE.findall(text)}


def _unsupported_claims(text: str, profile_text: str, allowed_numbers: set[str]) -> list[str]:
    """Numbers and known tech terms in AI-written text that the profile never mentions."""
    claims = sorted(_numbers(text) - allowed_numbers)
    for term in TECH_TERMS:
        if term in GENERIC_TERMS or not _mentions_term(term, text):
            continue
        spellings = next((group for group in TERM_ALIASES if term in group), {term})
        if not any(_mentions_term(s, profile_text) for s in spellings):
            claims.append(term)
    return claims


def _review_ai_wording(
    result: dict[str, Any], profile: dict[str, Any], job_description: str
) -> tuple[list[str], list[dict[str, str]]]:
    """Return (warnings, before/after changes) for everything the AI was free to reword."""
    cv = result["cv"]
    profile_text = _flatten_text(profile)
    profile_numbers = _numbers(profile_text)
    warnings: list[str] = []
    changes: list[dict[str, str]] = []

    def check(section: str, before: str, after: str) -> None:
        if before == after:
            return
        changes.append({"section": section, "before": before, "after": after})
        claims = _unsupported_claims(after, profile_text, profile_numbers)
        if claims:
            warnings.append(f"{section} mentions {', '.join(claims)}, which is not in your profile.")

    old_title = str(profile.get("title") or "").strip()
    check("Title", old_title, cv["title"])
    if old_title and cv["title"].lower() != old_title.lower():
        warnings.append(f'Your title was changed from "{old_title}" to "{cv["title"]}".')
    check("Summary", str(profile.get("summary") or "").strip(), cv["summary"])

    for entry, original in result["_sources"]:
        label = " at ".join(p for p in (entry.get("role"), entry.get("company")) if p) or entry.get("name", "")
        check(
            label,
            "\n".join(_clean_bullets(original.get("bullets"))),
            "\n".join(entry["bullets"]),
        )
    for original in result["_omitted"]:
        label = " at ".join(p for p in (original.get("role"), original.get("company")) if p) or original.get("name", "")
        warnings.append(f"Left out of this CV: {label}.")

    claims = _unsupported_claims(
        f"{result['email']['subject']}\n{result['email']['body']}",
        profile_text,
        profile_numbers | _numbers(job_description),
    )
    if claims:
        warnings.append(f"The email mentions {', '.join(claims)}, which is not in your profile.")
    return warnings, changes


def _sanitize_cv_against_profile(
    generated: dict[str, Any],
    profile: dict[str, Any],
    fallback_company: str,
    fallback_role: str,
    hr_email: str,
) -> dict[str, Any]:
    """Keep skills, employers, projects, dates and education exactly as in the profile.

    Free text (title, summary, bullets, email) cannot be verified here; see
    _review_ai_wording(), which flags suspicious additions for the user.
    """
    gen_cv = generated.get("cv") or {}
    if not isinstance(gen_cv, dict):
        gen_cv = {}

    # Strict skills whitelist (case-insensitive match mapped back to canonical profile spelling)
    profile_skills_map = {
        str(s).strip().lower(): str(s).strip()
        for s in profile.get("skills", [])
        if str(s).strip()
    }
    safe_skills: list[str] = []
    seen_skills: set[str] = set()
    for skill in gen_cv.get("skills", []):
        key = str(skill).strip().lower()
        if key in profile_skills_map and key not in seen_skills:
            safe_skills.append(profile_skills_map[key])
            seen_skills.add(key)
    if not safe_skills:
        safe_skills = list(profile_skills_map.values())

    # Employers, roles, dates and project names always come from the profile
    exp_pairs, omitted_exp = _match_entries(
        gen_cv.get("experience"), profile.get("experience") or [], ("company", "role")
    )
    proj_pairs, omitted_proj = _match_entries(
        gen_cv.get("projects"), profile.get("projects") or [], ("name",)
    )
    safe_experience = [
        {
            **{f: str(orig.get(f) or "").strip() for f in ("role", "company", "location", "dates")},
            "bullets": bullets,
        }
        for orig, bullets in exp_pairs
    ]
    safe_projects = [
        {
            **{f: str(orig.get(f) or "").strip() for f in ("name", "tech", "dates", "link")},
            "bullets": bullets,
        }
        for orig, bullets in proj_pairs
    ]

    # Education & certifications always strictly mirror verified profile entries
    safe_education = [
        {
            "school": str(e.get("school", "")).strip(),
            "degree": str(e.get("degree", "")).strip(),
            "dates": str(e.get("dates", "")).strip(),
            "location": str(e.get("location", "")).strip(),
            "details": str(e.get("details", "")).strip(),
        }
        for e in profile.get("education", [])
    ]
    safe_certs = [
        {
            "name": str(c.get("name", "")).strip(),
            "issuer": str(c.get("issuer", "")).strip(),
            "date": str(c.get("date", "")).strip(),
            "url": str(c.get("url", "")).strip(),
        }
        for c in profile.get("certifications", [])
    ]

    company = str(generated.get("company") or "").strip() or fallback_company
    role = str(generated.get("role") or "").strip() or fallback_role
    gen_email = generated.get("email") if isinstance(generated.get("email"), dict) else {}

    safe_cv = {
        "name": str(profile.get("name", "")).strip(),
        "title": str(gen_cv.get("title") or profile.get("title") or "").strip(),
        "email": str(profile.get("email", "")).strip(),
        "phone": str(profile.get("phone", "")).strip(),
        "location": str(profile.get("location", "")).strip(),
        "links": [
            {"label": str(l.get("label", "")).strip(), "url": str(l.get("url", "")).strip()}
            for l in profile.get("links", [])
            if str(l.get("url", "")).strip()
        ],
        "summary": str(gen_cv.get("summary") or profile.get("summary") or "").strip(),
        "skills": safe_skills,
        "experience": safe_experience,
        "projects": safe_projects,
        "education": safe_education,
        "certifications": safe_certs,
    }

    return {
        "company": company,
        "role": role,
        "date": dt.date.today().isoformat(),
        "cv": safe_cv,
        "email": {
            "to": hr_email.strip(),
            "subject": str(gen_email.get("subject") or f"Application for {role} - {_display_name(safe_cv['name'])}").strip(),
            "body": _build_ai_email(gen_email, safe_cv),
        },
        # Internal: consumed by generate_application() and not sent to the browser
        "_sources": [
            *zip(safe_experience, (orig for orig, _ in exp_pairs)),
            *zip(safe_projects, (orig for orig, _ in proj_pairs)),
        ],
        "_omitted": [*omitted_exp, *omitted_proj],
    }


def describe_ai_error(exc: Exception) -> str:
    """Explain an AI failure without exposing URLs, headers or response bodies."""
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        if code in (400, 401, 403):
            return f"the provider rejected the request (HTTP {code}). Check the API key and model in backend/.env."
        if code == 404:
            return "the configured model was not found (HTTP 404). Check the model name in backend/.env."
        if code == 429:
            return "the rate limit or quota was reached (HTTP 429). Try again later."
        if code == 503:
            return "the AI service is overloaded right now (HTTP 503). Try again in a minute."
        return f"the provider returned an error (HTTP {code})."
    if isinstance(exc, httpx.TimeoutException):
        return "the provider took too long to respond."
    if isinstance(exc, httpx.HTTPError):
        return "the provider could not be reached. Check your internet connection."
    return "the provider returned an unexpected response."


RETRY_DELAYS = (1.0, 3.0)  # seconds to wait before the second and third attempt


async def _with_retries(attempt: Any) -> dict[str, Any]:
    """Retry brief provider problems: overloaded servers and malformed replies."""
    for delay in (*RETRY_DELAYS, None):
        try:
            return await attempt()
        except httpx.HTTPStatusError as exc:
            if delay is None or exc.response.status_code < 500:
                raise
        except (ValueError, KeyError, IndexError, TypeError):
            if delay is None:
                raise
        await asyncio.sleep(delay)
    raise AssertionError("unreachable")


def _gemini_schema(example: Any) -> dict[str, Any]:
    """Turn the example structure used in our prompts into a schema Gemini must follow."""
    if isinstance(example, dict):
        return {
            "type": "OBJECT",
            "properties": {key: _gemini_schema(value) for key, value in example.items()},
            "required": list(example),
            "propertyOrdering": list(example),
        }
    if isinstance(example, list):
        return {"type": "ARRAY", "items": _gemini_schema(example[0])}
    return {"type": "STRING"}


async def _call_gemini(system_prompt: str, user_prompt: str, model: str) -> dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": 0.25,
            "responseMimeType": "application/json",
            "responseSchema": _gemini_schema(json.loads(user_prompt)["required_json_schema"]),
        },
    }
    async def attempt() -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, headers={"x-goog-api-key": api_key}, json=payload)
            resp.raise_for_status()
            data = resp.json()
        # Thinking models may put their reasoning in separate parts; only the answer is wanted
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        return _extract_json_object(text)

    return await _with_retries(attempt)


async def _call_openai(system_prompt: str, user_prompt: str, model: str) -> dict[str, Any]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    url = "https://api.openai.com/v1/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.25,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    async def attempt() -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        text = data["choices"][0]["message"]["content"]
        return _extract_json_object(text)

    return await _with_retries(attempt)


async def generate_application(
    profile: dict[str, Any],
    job_description: str,
    hr_email: str = "",
    google_form_url: str = "",
) -> dict[str, Any]:
    """Generate a tailored CV JSON and short professional email."""
    status = get_ai_status()
    fallback_company, fallback_role = _extract_company_and_role(job_description)

    detected_email = hr_email.strip() or _extract_recruiter_email(job_description)
    detected_form = google_form_url.strip() or _extract_google_form_url(job_description)

    if not status["configured"]:
        result = _tailor_locally(profile, job_description, detected_email, detected_form)
        result["detected_hr_email"] = detected_email
        result["detected_google_form_url"] = detected_form
        result["ats"] = _compute_ats_match(result["cv"], job_description)
        return result

    system_prompt, user_prompt = _build_llm_prompt(
        profile, job_description, detected_email, detected_form
    )

    try:
        if status["provider"] == "gemini":
            raw = await _call_gemini(system_prompt, user_prompt, status["model"])
        else:
            raw = await _call_openai(system_prompt, user_prompt, status["model"])

        sanitized = _sanitize_cv_against_profile(
            raw, profile, fallback_company, fallback_role, detected_email
        )
        if not sanitized["email"]["body"]:
            local = _tailor_locally(profile, job_description, detected_email, detected_form)
            sanitized["email"]["body"] = local["email"]["body"]
        requested_subject = _extract_requested_subject(
            job_description, _display_name(sanitized["cv"]["name"])
        )
        if requested_subject:
            sanitized["email"]["subject"] = requested_subject
        sanitized["warnings"], sanitized["changes"] = _review_ai_wording(
            sanitized, profile, job_description
        )
        del sanitized["_sources"], sanitized["_omitted"]
        sanitized["mode"] = status["provider"]
        sanitized["detected_hr_email"] = detected_email
        sanitized["detected_google_form_url"] = detected_form
        sanitized["ats"] = _compute_ats_match(sanitized["cv"], job_description)
        sanitized["notice"] = (
            f"Tailored with {status['provider'].title()} ({status['model']}). Skills, employers and "
            "dates come from your profile. The title, summary, bullets and email were written by "
            "AI, so read them before sending."
        )
        return sanitized
    except Exception as exc:
        fallback = _tailor_locally(profile, job_description, detected_email, detected_form)
        fallback["detected_hr_email"] = detected_email
        fallback["detected_google_form_url"] = detected_form
        fallback["ats"] = _compute_ats_match(fallback["cv"], job_description)
        fallback["notice"] = (
            f"AI tailoring failed: {describe_ai_error(exc)} "
            "Fell back to local keyword tailoring using only your profile data."
        )
        return fallback
