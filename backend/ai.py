"""AI tailoring module for Job Application Assistant.

Reads API credentials from backend/.env (supports Gemini or OpenAI).
Strictly grounded in data/profile.json: never invents skills, projects,
experience, education, certifications, or metrics. Reorders and rewords
only facts present in the user's profile to match the job description.

If no API key is configured, falls back to a deterministic local tailoring
engine that reorders existing profile items by keyword relevance.
"""

from __future__ import annotations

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
            "model": os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash",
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
            "model": os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash",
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
    jd_low = (job_description or "").lower()
    cv_blob = " ".join([
        str(cv.get("title", "")),
        str(cv.get("summary", "")),
        " ".join(str(s) for s in cv.get("skills", [])),
        " ".join(
            " ".join([str(e.get("role", "")), " ".join(str(b) for b in e.get("bullets", []))])
            for e in cv.get("experience", [])
        ),
        " ".join(
            " ".join([str(p.get("name", "")), str(p.get("tech", "")), " ".join(str(b) for b in p.get("bullets", []))])
            for p in cv.get("projects", [])
        ),
    ]).lower()

    # Check known tech/skill terms appearing in the JD
    jd_terms: list[str] = []
    seen: set[str] = set()
    for term in TECH_TERMS:
        if re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", jd_low) and term not in seen:
            seen.add(term)
            jd_terms.append(term)

    # Also include candidate's own skills if mentioned verbatim in the JD
    for skill in cv.get("skills", []):
        s_clean = str(skill).strip()
        s_low = s_clean.lower()
        if s_low and s_low not in seen and re.search(r"(?<![a-z0-9])" + re.escape(s_low) + r"(?![a-z0-9])", jd_low):
            seen.add(s_low)
            jd_terms.append(s_clean)

    if not jd_terms:
        jd_tokens = sorted(_extract_tokens(job_description))[:15]
        matched = [t for t in jd_tokens if t in cv_blob]
        missing = [t for t in jd_tokens if t not in cv_blob][:8]
        score = int(round((len(matched) / len(jd_tokens)) * 100)) if jd_tokens else 0
        return {"score": score, "matched": matched, "missing": missing}

    matched = [t for t in jd_terms if re.search(r"(?<![a-z0-9])" + re.escape(t.lower()) + r"(?![a-z0-9])", cv_blob)]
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


def _extract_company_and_role(job_description: str) -> tuple[str, str]:
    """Extract job title and company name from a JD without guessing missing companies."""
    lines = [ln.strip() for ln in job_description.splitlines() if ln.strip()]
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
                if not role:
                    role = meaningful[0]
            elif len(meaningful) >= 2:
                a, b = meaningful[0], meaningful[1]
                if not role:
                    role = a
                # Only treat second part as a company if it does NOT look like another role title
                if not company and not _looks_like_role_title(b) and len(b) <= 50:
                    company = b
        elif " at " in first.lower() or " @ " in first:
            m_at = re.match(r"^(.{3,60}?)\s+(?:at|@)\s+([A-Za-z0-9&.'\- ]{2,50})$", first, re.I)
            if m_at:
                left_part = m_at.group(1).strip()
                right_part = m_at.group(2).strip(" -|.,")
                if not _is_hiring_banner(left_part) and not role:
                    role = left_part
                if not company and not _looks_like_role_title(right_part):
                    company = right_part
        elif not role and not _is_hiring_banner(first) and len(first) <= 75:
            role = first

    # 3. Body patterns for role (e.g. "We are looking for a skilled IT Support Engineer to join")
    if not role:
        m_body_role = re.search(
            r"(?:looking|seeking|hiring)\s+(?:for\s+)?(?:a|an)\s+(?:[a-z]+\s+(?:and\s+[a-z]+\s+)?)?([A-Z][A-Za-z0-9/+&-]+(?:\s+[A-Z][A-Za-z0-9/+&-]+){0,4})\s+(?:to\s+join|who\s+|with\s+|for\s+)",
            job_description,
        )
        if m_body_role:
            candidate_role = m_body_role.group(1).strip()
            if _looks_like_role_title(candidate_role):
                role = candidate_role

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


def _tailor_locally(
    profile: dict[str, Any],
    job_description: str,
    hr_email: str,
    google_form_url: str,
) -> dict[str, Any]:
    """Deterministic fallback that ONLY reorders/selects real profile items."""
    company, role = _extract_company_and_role(job_description)
    jd_lower = job_description.lower()
    jd_tokens = _extract_tokens(job_description)

    # Sort skills: exact JD substring matches first, then token overlap, preserving original order as tie-breaker
    raw_skills = [str(s).strip() for s in profile.get("skills", []) if str(s).strip()]

    def skill_matches_jd(skill: str) -> bool:
        s_low = skill.lower()
        if re.search(r"(?<![a-z0-9])" + re.escape(s_low) + r"(?![a-z0-9])", jd_lower):
            return True
        # Handle parenthetical skills like "Linux (Alpine and Ubuntu)" -> check base name "linux"
        base = re.sub(r"\s*\([^)]*\)\s*", "", s_low).strip()
        if len(base) >= 2 and re.search(r"(?<![a-z0-9])" + re.escape(base) + r"(?![a-z0-9])", jd_lower):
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

    name = cv["name"] or "Applicant"
    skill_phrase = (
        f"my hands-on experience with {', '.join(matched_skills[:4])}"
        if matched_skills
        else "my background and technical experience"
    )
    latest_exp = tailored_experience[0] if tailored_experience else None
    exp_line = (
        f"Most recently, I worked as {latest_exp['role']} at {latest_exp['company']}."
        if latest_exp and latest_exp.get("role") and latest_exp.get("company")
        else ""
    )
    form_line = (
        f"\n\nI have also noted the application form ({google_form_url}) and will complete it as well."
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

    email_body = (
        f"Hello Hiring Team,\n\n"
        f"{opening} "
        f"With {skill_phrase}, I believe my background aligns well with the requirements for this role."
        f"{(' ' + exp_line) if exp_line else ''}\n\n"
        f"I have attached my tailored CV for your review and would welcome the opportunity to discuss how I can contribute to {closing_target}."
        f"{form_line}\n\n"
        f"Thank you for your time and consideration.\n\n"
        f"Best regards,\n"
        f"{name}\n"
        f"{cv['email']}"
        f"{(' | ' + cv['phone']) if cv['phone'] else ''}"
    )

    return {
        "company": company,
        "role": role,
        "date": dt.date.today().isoformat(),
        "cv": cv,
        "email": {
            "to": hr_email.strip(),
            "subject": f"Application for {role} - {name}",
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
        "7. Write a short, warm, professional application email (100-180 words).\n"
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
                    "body": "string (plain text professional email body with greeting and sign-off)",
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


def _sanitize_cv_against_profile(
    generated: dict[str, Any],
    profile: dict[str, Any],
    fallback_company: str,
    fallback_role: str,
    hr_email: str,
) -> dict[str, Any]:
    """Enforce profile truthfulness after LLM generation."""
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

    # Strict experience verification by (company, role) pair
    profile_exp_map: dict[tuple[str, str], dict[str, Any]] = {}
    for exp in profile.get("experience", []):
        key = (str(exp.get("company", "")).strip().lower(), str(exp.get("role", "")).strip().lower())
        profile_exp_map[key] = exp

    safe_experience: list[dict[str, Any]] = []
    seen_exp: set[tuple[str, str]] = set()
    for exp in gen_cv.get("experience", []):
        if not isinstance(exp, dict):
            continue
        key = (str(exp.get("company", "")).strip().lower(), str(exp.get("role", "")).strip().lower())
        if key in profile_exp_map and key not in seen_exp:
            orig = profile_exp_map[key]
            bullets = [str(b).strip() for b in exp.get("bullets", []) if str(b).strip()]
            if not bullets:
                bullets = [str(b).strip() for b in orig.get("bullets", []) if str(b).strip()]
            safe_experience.append({
                "role": str(orig.get("role", "")).strip(),
                "company": str(orig.get("company", "")).strip(),
                "location": str(orig.get("location", "")).strip(),
                "dates": str(orig.get("dates", "")).strip(),
                "bullets": bullets,
            })
            seen_exp.add(key)
    if not safe_experience:
        safe_experience = [
            {
                "role": str(exp.get("role", "")).strip(),
                "company": str(exp.get("company", "")).strip(),
                "location": str(exp.get("location", "")).strip(),
                "dates": str(exp.get("dates", "")).strip(),
                "bullets": [str(b).strip() for b in exp.get("bullets", []) if str(b).strip()],
            }
            for exp in profile.get("experience", [])
        ]

    # Strict projects verification by project name
    profile_proj_map: dict[str, dict[str, Any]] = {
        str(p.get("name", "")).strip().lower(): p
        for p in profile.get("projects", [])
        if str(p.get("name", "")).strip()
    }
    safe_projects: list[dict[str, Any]] = []
    seen_proj: set[str] = set()
    for proj in gen_cv.get("projects", []):
        if not isinstance(proj, dict):
            continue
        key = str(proj.get("name", "")).strip().lower()
        if key in profile_proj_map and key not in seen_proj:
            orig = profile_proj_map[key]
            bullets = [str(b).strip() for b in proj.get("bullets", []) if str(b).strip()]
            if not bullets:
                bullets = [str(b).strip() for b in orig.get("bullets", []) if str(b).strip()]
            safe_projects.append({
                "name": str(orig.get("name", "")).strip(),
                "tech": str(orig.get("tech", "")).strip(),
                "dates": str(orig.get("dates", "")).strip(),
                "link": str(orig.get("link", "")).strip(),
                "bullets": bullets,
            })
            seen_proj.add(key)
    if not safe_projects and profile.get("projects"):
        safe_projects = [
            {
                "name": str(p.get("name", "")).strip(),
                "tech": str(p.get("tech", "")).strip(),
                "dates": str(p.get("dates", "")).strip(),
                "link": str(p.get("link", "")).strip(),
                "bullets": [str(b).strip() for b in p.get("bullets", []) if str(b).strip()],
            }
            for p in profile.get("projects", [])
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
            "subject": str(gen_email.get("subject") or f"Application for {role} - {safe_cv['name']}").strip(),
            "body": str(gen_email.get("body") or "").strip(),
        },
    }


async def _call_gemini(system_prompt: str, user_prompt: str, model: str) -> dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": 0.25,
            "responseMimeType": "application/json",
        },
    }
    async with httpx.AsyncClient(timeout=45.0) as client:
        resp = await client.post(url, params={"key": api_key}, json=payload)
        resp.raise_for_status()
        data = resp.json()
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    return _extract_json_object(text)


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
    async with httpx.AsyncClient(timeout=45.0) as client:
        resp = await client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    text = data["choices"][0]["message"]["content"]
    return _extract_json_object(text)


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
        sanitized["mode"] = status["provider"]
        sanitized["detected_hr_email"] = detected_email
        sanitized["detected_google_form_url"] = detected_form
        sanitized["ats"] = _compute_ats_match(sanitized["cv"], job_description)
        sanitized["notice"] = (
            f"Tailored with {status['provider'].title()} ({status['model']}) and verified "
            "against your profile so no skills or entries were invented."
        )
        return sanitized
    except Exception as exc:
        fallback = _tailor_locally(profile, job_description, detected_email, detected_form)
        fallback["detected_hr_email"] = detected_email
        fallback["detected_google_form_url"] = detected_form
        fallback["ats"] = _compute_ats_match(fallback["cv"], job_description)
        fallback["notice"] = (
            f"AI call ({status['provider']}) failed ({exc.__class__.__name__}: {exc}). "
            "Fell back to local keyword tailoring using only your profile data."
        )
        return fallback
