"""CV file text extraction and structured profile parsing.

Supports PDF (.pdf), Word (.docx), and plain text (.txt, .md) files.
Uses the configured LLM in backend/.env when available, and falls back to
a deterministic local parser that extracts ONLY text present in the CV.
"""

from __future__ import annotations

import io
import json
import re
from pathlib import Path
from typing import Any

from ai import _call_gemini, _call_openai, describe_ai_error, get_ai_status

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

SECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "education_and_certs",
        re.compile(
            r"^(?:education|academic\s+background)\s*(?:&|and|/|,)\s*(?:certifications?|licenses?|credentials|courses?|training)\s*:?$",
            re.I,
        ),
    ),
    (
        "summary",
        re.compile(
            r"^(?:professional\s+|career\s+|executive\s+)?(?:summary|profile|objective|about(?:\s+me)?|overview)\s*:?$",
            re.I,
        ),
    ),
    (
        "skills",
        re.compile(
            r"^(?:technical\s+|core\s+|key\s+|relevant\s+)?(?:skills|technologies|tech\s+stack|competencies|tools(?:\s*(?:&|and)\s*technologies)?)\s*:?$",
            re.I,
        ),
    ),
    (
        "experience",
        re.compile(
            r"^(?:work\s+|professional\s+|relevant\s+|internship\s+)?(?:experience|employment(?:\s+history)?|career\s+history)\s*:?$",
            re.I,
        ),
    ),
    (
        "projects",
        re.compile(
            r"^(?:selected\s+|personal\s+|key\s+|academic\s+|featured\s+)?projects\s*:?$",
            re.I,
        ),
    ),
    (
        "education",
        re.compile(
            r"^(?:education|academic\s+background|academics|qualifications)\s*:?$",
            re.I,
        ),
    ),
    (
        "certifications",
        re.compile(
            r"^(?:certifications?|licenses?(?:\s*(?:&|and)\s*certifications?)?|credentials|courses?\s*(?:&|and)\s*certifications?)\s*:?$",
            re.I,
        ),
    ),
]

MONTH_NAME = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?"
DATE_TOKEN = rf"(?:{MONTH_NAME}\s+\d{{2,4}}|\d{{4}}|\d{{1,2}}[/-]\d{{2,4}})"
DATE_RANGE_RE = re.compile(
    rf"{DATE_TOKEN}\s*(?:[-–—]|to)\s*(?:{DATE_TOKEN}|Present|Current|Now)",
    re.I,
)
MONTH_YEAR_RE = re.compile(rf"\b{MONTH_NAME}\s+(?:19|20)\d{{2}}\b", re.I)
SINGLE_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d[\d\s\-().]{7,}\d)")
URL_RE = re.compile(
    r"(?:https?://[^\s|,)\]>]+|(?:www\.)?(?:linkedin\.com|github\.com|gitlab\.com|behance\.net|dribbble\.com)/[^\s|,)\]>]+)",
    re.I,
)
BULLET_PREFIX_RE = re.compile(r"^\s*(?:[•▪◦‣\-\–\—*]|\d+[.)])\s+")
DEGREE_OR_SCHOOL_RE = re.compile(
    r"\b(?:B\.?S\.?|B\.?A\.?|B\.?Sc\.?|B\.?E\.?|B\.?Tech|M\.?S\.?|M\.?A\.?|M\.?Sc\.?|M\.?Tech|MBA|Ph\.?D|Bachelor|Master|Associate|Diploma|University|College|School|Institute|CGPA|GPA)\b",
    re.I,
)
TOOLS_PREFIX_RE = re.compile(r"^(?:tools|tech(?:nologies)?|stack|built\s+with)\s*:\s*", re.I)


def _clean_url(url: str) -> str:
    u = str(url or "").strip().strip(".,;)>]")
    if not u or u.lower().startswith("mailto:"):
        return ""
    if not u.lower().startswith(("http://", "https://")):
        u = f"https://{u}"
    return u


def _label_for_url(url: str) -> str:
    low = url.lower()
    if "linkedin.com" in low:
        return "LinkedIn"
    if "github.com" in low:
        return "GitHub"
    if "gitlab.com" in low:
        return "GitLab"
    if "behance" in low or "dribbble" in low:
        return "Portfolio"
    return "Website"


def extract_text_and_links_from_cv_bytes(filename: str, content: bytes) -> tuple[str, list[str]]:
    """Extract plain text and any embedded hyperlink URLs from PDF, DOCX, or TXT/MD."""
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '{ext or 'unknown'}'. Upload a .pdf, .docx, .txt, or .md file."
        )
    if not content:
        raise ValueError("The uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError("File is too large. Maximum allowed size is 10 MB.")

    embedded_urls: list[str] = []

    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(content))
        pages_text: list[str] = []
        for page in reader.pages:
            try:
                extracted = page.extract_text(extraction_mode="layout") or ""
            except Exception:
                extracted = ""
            if not extracted.strip():
                extracted = page.extract_text() or ""
            if extracted.strip():
                extracted = re.sub(r"[\x7f\uf0b7\u2023\u25aa\u25cf\u25e6\u00b7]+", "•", extracted)
                pages_text.append(extracted)

            annots = page.get("/Annots") or []
            for annot_ref in annots:
                try:
                    annot = annot_ref.get_object()
                    action = annot.get("/A")
                    if action and action.get("/URI"):
                        uri = _clean_url(str(action.get("/URI")))
                        if uri:
                            embedded_urls.append(uri)
                except Exception:
                    continue
        text = "\n".join(pages_text)
    elif ext == ".docx":
        from docx import Document

        doc = Document(io.BytesIO(content))
        parts: list[str] = []
        for para in doc.paragraphs:
            if para.text.strip():
                parts.append(para.text)
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(
                    cell.text.strip().replace("\n", " ")
                    for cell in row.cells
                    if cell.text.strip()
                )
                if row_text:
                    parts.append(row_text)
        try:
            for rel in doc.part.rels.values():
                if "hyperlink" in rel.reltype and rel.target_ref:
                    uri = _clean_url(str(rel.target_ref))
                    if uri:
                        embedded_urls.append(uri)
        except Exception:
            pass
        text = "\n".join(parts)
    else:
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = content.decode("latin-1", errors="ignore")

    text = text.lstrip("\ufeff").replace("\ufeff", "")
    text = re.sub(r"\r\n?", "\n", text)
    text = "\n".join(re.sub(r"[ \t]{3,}", "  ", ln).strip() for ln in text.splitlines())
    text = text.strip()
    if len(text) < 20:
        raise ValueError(
            "Could not extract readable text from this file. If it is a scanned image PDF, upload a text-based PDF, DOCX, or TXT file."
        )
    return text, embedded_urls


def _empty_profile() -> dict[str, Any]:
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


def _match_section(line: str) -> str | None:
    cleaned = line.strip().strip(":-–—|").strip()
    if not cleaned or len(cleaned) > 55:
        return None
    for section_name, pattern in SECTION_PATTERNS:
        if pattern.match(cleaned):
            return section_name
    return None


def _looks_like_location(text: str) -> bool:
    t = text.strip()
    if not t or len(t) > 50 or "@" in t or URL_RE.search(t) or PHONE_RE.search(t):
        return False
    if t.lower() in {"remote", "hybrid", "on-site", "onsite"}:
        return True
    if re.search(r"^[A-Za-z .'-]+,\s*[A-Za-z .'-]+$", t):
        return True
    return False


def _split_heading_and_date(line: str) -> tuple[str, str]:
    m = DATE_RANGE_RE.search(line)
    if m:
        date_str = m.group(0).strip()
        left = (line[: m.start()] + " " + line[m.end() :]).strip(" |–—-,()")
        left = re.sub(r"\s{2,}", " ", left)
        return left, date_str
    m_my = MONTH_YEAR_RE.search(line)
    if m_my:
        date_str = m_my.group(0).strip()
        left = (line[: m_my.start()] + " " + line[m_my.end() :]).strip(" |–—-,()")
        left = re.sub(r"\s{2,}", " ", left)
        return left, date_str
    m_year = re.search(r"\(?\b((?:19|20)\d{2})\b\)?\s*$", line)
    if m_year:
        date_str = m_year.group(1)
        left = line[: m_year.start()].strip(" |–—-,()")
        return left, date_str
    return line.strip(), ""


def _split_company_location(text: str) -> tuple[str, str]:
    """Split 'AICYRO Solutions, Islamabad' into ('AICYRO Solutions', 'Islamabad')."""
    t = text.strip()
    if "," in t:
        parts = [p.strip() for p in t.split(",", 1)]
        if len(parts) == 2 and parts[0] and parts[1] and len(parts[1]) <= 35:
            # Avoid splitting company suffixes like "Inc." or "Ltd." or "LLC"
            if parts[1].lower().strip(".") not in {"inc", "ltd", "llc", "corp", "co", "pvt"}:
                return parts[0], parts[1]
    return t, ""


def _parse_skills_lines(lines: list[str]) -> list[str]:
    cleaned_lines = []
    for ln in lines:
        stripped = re.sub(r"^[A-Za-z0-9 &/+#-]{2,32}:\s*", "", ln.strip())
        if stripped:
            cleaned_lines.append(stripped)
    tokens = re.split(r"[,•▪◦‣\x7f\u00b7\uf0b7|\n;]+", "\n".join(cleaned_lines))
    skills: list[str] = []
    seen: set[str] = set()
    for tok in tokens:
        s = tok.strip(" -–—*.\t")
        if not s or len(s) > 55:
            continue
        low = s.lower()
        if low not in seen:
            seen.add(low)
            skills.append(s)
    return skills[:60]


def _is_experience_heading(line: str) -> bool:
    """True when a non-bullet line looks like a new job heading, NOT a wrapped bullet."""
    if DATE_RANGE_RE.search(line):
        return True
    if " | " in line and len(line) <= 110:
        return True
    if (" — " in line or " – " in line) and len(line) <= 100 and not line.endswith("."):
        return True
    return False


def _parse_experience_lines(lines: list[str]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        is_bullet = bool(BULLET_PREFIX_RE.match(line))

        if is_bullet:
            bullet = BULLET_PREFIX_RE.sub("", line).strip()
            if current is None:
                current = {"role": "", "company": "", "location": "", "dates": "", "bullets": []}
                entries.append(current)
            if bullet:
                current["bullets"].append(bullet)
            continue

        # Continuation line of a wrapped bullet! (Prevents "cycles." / "resolution." becoming new roles)
        if current is not None and current["bullets"] and not _is_experience_heading(line):
            current["bullets"][-1] = f"{current['bullets'][-1]} {line}".strip()
            continue

        left, dates = _split_heading_and_date(line)

        # If current entry has no dates/bullets yet and this line supplies date (+ optional location)
        if current is not None and not current["bullets"] and not current["dates"] and dates:
            if not left or _looks_like_location(left):
                current["dates"] = dates
                if left and not current["location"]:
                    current["location"] = left
                continue
            if not current["company"]:
                comp, loc = _split_company_location(left)
                current["company"] = comp
                if loc and not current["location"]:
                    current["location"] = loc
                current["dates"] = dates
                continue

        # If current entry has no bullets yet and this line is a pure location or company subtitle
        if current is not None and not current["bullets"] and not dates and not line.endswith("."):
            if _looks_like_location(line) and not current["location"]:
                current["location"] = line
                continue
            if not current["company"] and len(line) <= 60:
                comp, loc = _split_company_location(line)
                current["company"] = comp
                if loc and not current["location"]:
                    current["location"] = loc
                continue

        # New experience heading
        parts = [p.strip() for p in re.split(r"\s*[|–—]\s*", left) if p.strip()]
        role = ""
        company = ""
        location = ""
        if len(parts) >= 3:
            role, company, location = parts[0], parts[1], parts[2]
        elif len(parts) == 2:
            role = parts[0]
            company, location = _split_company_location(parts[1])
        else:
            # Handle "Role - Company" or "Role at Company"
            m_sep = re.split(r"\s+(?:-|at|@)\s+", left, maxsplit=1)
            if len(m_sep) == 2:
                role = m_sep[0].strip()
                company, location = _split_company_location(m_sep[1])
            else:
                role = left

        current = {
            "role": role,
            "company": company,
            "location": location,
            "dates": dates,
            "bullets": [],
        }
        entries.append(current)

    return [e for e in entries if e["role"] or e["company"] or e["bullets"]]


def _parse_projects_lines(lines: list[str]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    in_tech_wrap = False

    for raw in lines:
        line = raw.strip()
        if not line:
            in_tech_wrap = False
            continue
        is_bullet = bool(BULLET_PREFIX_RE.match(line))

        if is_bullet:
            in_tech_wrap = False
            bullet = BULLET_PREFIX_RE.sub("", line).strip()
            if current is None:
                current = {"name": "", "tech": "", "dates": "", "link": "", "bullets": []}
                entries.append(current)
            if bullet:
                current["bullets"].append(bullet)
            continue

        # Continuation line of a wrapped bullet inside a project
        if current is not None and current["bullets"] and not DATE_RANGE_RE.search(line) and " | " not in line:
            current["bullets"][-1] = f"{current['bullets'][-1]} {line}".strip()
            continue

        # Continuation line of a wrapped "Tools: ..." line (e.g. ends with comma on previous line)
        if current is not None and not current["bullets"] and in_tech_wrap:
            sep = " " if current["tech"].endswith(",") else ", "
            current["tech"] = f"{current['tech']}{sep}{line}".strip()
            in_tech_wrap = line.endswith(",")
            continue

        # Metadata line under a project heading (contains URL and/or "Tools:/Tech:/Stack:")
        m_url = URL_RE.search(line)
        has_tools = bool(TOOLS_PREFIX_RE.search(line)) or bool(re.search(r"\|\s*(?:tools|tech|stack)\s*:", line, re.I))
        if current is not None and not current["bullets"] and (m_url or has_tools):
            meta = line
            if m_url:
                current["link"] = _clean_url(m_url.group(0))
                meta = meta.replace(m_url.group(0), "").strip(" |–—-")
            meta = re.sub(r"^\s*\|\s*", "", meta)
            meta = TOOLS_PREFIX_RE.sub("", meta).strip()
            if meta:
                in_tech_wrap = line.endswith(",")
                current["tech"] = (current["tech"] + (", " if current["tech"] else "") + meta).strip()
                if not in_tech_wrap:
                    current["tech"] = current["tech"].strip(", ")
            continue

        # New project heading
        in_tech_wrap = False
        left, dates = _split_heading_and_date(line)
        link = ""
        if m_url:
            link = _clean_url(m_url.group(0))
            left = left.replace(m_url.group(0), "").strip(" |–—-[]()")
        left = re.sub(r"\s*\[(?:link|repo|github|demo)\]\s*", "", left, flags=re.I).strip()

        parts = [p.strip() for p in re.split(r"\s*[|–—]\s*", left) if p.strip()]
        name = parts[0] if parts else left
        tech = ""
        if len(parts) >= 2:
            second = parts[1]
            # Keep descriptive subtitle like "Personal Project" out of tech unless it looks like a stack
            if not re.match(r"^(?:personal|academic|team|open[- ]source|capstone|side)\s+project$", second, re.I):
                tech = second
            elif not dates:
                dates = ""

        current = {"name": name, "tech": tech, "dates": dates, "link": link, "bullets": []}
        entries.append(current)

    return [p for p in entries if p["name"] or p["bullets"]]


def _parse_single_education_line(line: str) -> dict[str, Any]:
    """Parse pipe-separated education lines like:
    'BS, Computer Science | National University of Modern Languages (NUML) | Jul 2026 | CGPA: 3.32'
    """
    if "|" in line:
        parts = [p.strip() for p in line.split("|") if p.strip()]
        degree = ""
        school = ""
        dates = ""
        location = ""
        details_parts: list[str] = []
        for part in parts:
            if not dates and (DATE_RANGE_RE.fullmatch(part) or MONTH_YEAR_RE.fullmatch(part) or SINGLE_YEAR_RE.fullmatch(part)):
                dates = part
            elif re.match(r"^(?:c?gpa|grade|honors|coursework|score|percentage)\b", part, re.I):
                details_parts.append(part)
            elif not degree:
                degree = part
            elif not school:
                school = part
            elif _looks_like_location(part) and not location:
                location = part
            else:
                details_parts.append(part)
        return {
            "degree": degree,
            "school": school,
            "dates": dates,
            "location": location,
            "details": " | ".join(details_parts),
        }

    left, dates = _split_heading_and_date(line)
    parts = [p.strip() for p in re.split(r"\s+[–—-]\s+", left, maxsplit=1) if p.strip()]
    degree = parts[0] if parts else left
    school = parts[1] if len(parts) > 1 else ""
    return {
        "degree": degree,
        "school": school,
        "dates": dates,
        "location": "",
        "details": "",
    }


def _parse_education_lines(lines: list[str]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    for raw in lines:
        line = BULLET_PREFIX_RE.sub("", raw).strip()
        if not line:
            continue

        if "|" in line:
            current = _parse_single_education_line(line)
            entries.append(current)
            continue

        left, dates = _split_heading_and_date(line)

        if current is not None and not current["school"] and (
            dates or not re.match(r"^(?:c?gpa|coursework|honors|grade)\b", line, re.I)
        ):
            if dates and not current["dates"]:
                current["dates"] = dates
            if left and not _looks_like_location(left):
                current["school"] = left
            elif left and not current["location"]:
                current["location"] = left
            continue

        if current is not None and not dates and (
            re.match(r"^(?:c?gpa|coursework|honors|grade)\b", line, re.I) or _looks_like_location(line)
        ):
            if _looks_like_location(line) and not current["location"]:
                current["location"] = line
            else:
                current["details"] = (current["details"] + " " + line).strip()
            continue

        current = _parse_single_education_line(line)
        entries.append(current)

    return [e for e in entries if e["degree"] or e["school"]]


def _parse_certifications_lines(lines: list[str]) -> list[dict[str, Any]]:
    certs: list[dict[str, Any]] = []
    for raw in lines:
        line = BULLET_PREFIX_RE.sub("", raw).strip()
        if not line:
            continue
        date_str = ""
        m_my = MONTH_YEAR_RE.search(line)
        if m_my:
            date_str = m_my.group(0)
            cleaned = line.replace(date_str, "").strip(" ,-|–—()")
        else:
            year_match = SINGLE_YEAR_RE.search(line)
            date_str = year_match.group(0) if year_match else ""
            cleaned = re.sub(r"\(\s*(?:19|20)\d{2}\s*\)", "", line).strip()
            if date_str:
                cleaned = cleaned.replace(date_str, "").strip(" ,-|–—()")
        parts = [p.strip() for p in re.split(r"\s*[|–—]\s*", cleaned, maxsplit=1) if p.strip()]
        if len(parts) == 1 and " - " in cleaned:
            parts = [p.strip() for p in cleaned.split(" - ", 1) if p.strip()]
        name = parts[0] if parts else cleaned
        issuer = parts[1] if len(parts) > 1 else ""
        if name:
            certs.append({"name": name, "issuer": issuer, "date": date_str, "url": ""})
    return certs


def _parse_education_and_certs_lines(lines: list[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    edu_lines: list[str] = []
    cert_lines: list[str] = []
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if re.search(r"\b(?:certif|credential|license|microsoft|aws|google|coursera|udemy|cisco|comptia|oracle|meta)\b", line, re.I) and not DEGREE_OR_SCHOOL_RE.search(line):
            cert_lines.append(line)
        elif DEGREE_OR_SCHOOL_RE.search(line) or DATE_RANGE_RE.search(line):
            edu_lines.append(line)
        else:
            cert_lines.append(line)
    return _parse_education_lines(edu_lines), _parse_certifications_lines(cert_lines)


def _parse_cv_locally(raw_text: str, embedded_urls: list[str] | None = None) -> dict[str, Any]:
    """Deterministic fallback parser that extracts structured fields from CV text."""
    profile = _empty_profile()
    lines = [ln.strip() for ln in raw_text.splitlines()]

    header_lines: list[str] = []
    sections: dict[str, list[str]] = {}
    current_section: str | None = None

    for line in lines:
        if not line:
            continue
        matched = _match_section(line)
        if matched:
            current_section = matched
            sections.setdefault(current_section, [])
            continue
        if current_section is None:
            header_lines.append(line)
        else:
            sections[current_section].append(line)

    header_blob = "\n".join(header_lines)
    m_email = EMAIL_RE.search(raw_text)
    if m_email:
        profile["email"] = m_email.group(0)

    m_phone = PHONE_RE.search(header_blob or raw_text[:500])
    if m_phone:
        digits = re.sub(r"\D", "", m_phone.group(0))
        if 7 <= len(digits) <= 15:
            profile["phone"] = m_phone.group(0).strip()

    seen_urls: set[str] = set()
    for url_candidate in [*(m.group(0) for m in URL_RE.finditer(header_blob)), *(embedded_urls or [])]:
        url = _clean_url(url_candidate)
        if url and url.lower() not in seen_urls:
            seen_urls.add(url.lower())
            profile["links"].append({"label": _label_for_url(url), "url": url})

    # Name, title, and location from top header lines
    for idx, line in enumerate(header_lines):
        is_contact = bool("@" in line or URL_RE.search(line) or PHONE_RE.search(line))
        if is_contact:
            if "|" in line and not profile["location"]:
                for part in line.split("|"):
                    p = part.strip()
                    if (
                        p
                        and "@" not in p
                        and not URL_RE.search(p)
                        and not PHONE_RE.search(p)
                        and p.lower() not in {"linkedin", "github", "gitlab", "portfolio", "website"}
                        and _looks_like_location(p)
                    ):
                        profile["location"] = p
                        break
            continue
        if not profile["name"] and len(line) <= 65:
            profile["name"] = line
        elif not profile["title"] and len(line) <= 95 and idx <= 2:
            profile["title"] = line

    if "summary" in sections:
        profile["summary"] = " ".join(sections["summary"]).strip()
    if "skills" in sections:
        profile["skills"] = _parse_skills_lines(sections["skills"])
    if "experience" in sections:
        profile["experience"] = _parse_experience_lines(sections["experience"])
    if "projects" in sections:
        profile["projects"] = _parse_projects_lines(sections["projects"])
    if "education" in sections:
        profile["education"] = _parse_education_lines(sections["education"])
    if "certifications" in sections:
        profile["certifications"] = _parse_certifications_lines(sections["certifications"])
    if "education_and_certs" in sections:
        edu, certs = _parse_education_and_certs_lines(sections["education_and_certs"])
        profile["education"].extend(edu)
        profile["certifications"].extend(certs)

    if not any([profile["summary"], profile["skills"], profile["experience"], profile["projects"], profile["education"]]):
        profile["summary"] = " ".join(lines[:12]).strip()[:1200]

    return profile


def normalize_profile_dict(raw: dict[str, Any]) -> dict[str, Any]:
    """Ensure every expected key exists with clean types."""
    base = _empty_profile()
    for key in ("name", "title", "email", "phone", "location", "photo_url", "summary"):
        base[key] = str(raw.get(key) or "").strip()

    base["links"] = [
        {"label": str(l.get("label") or "").strip(), "url": str(l.get("url") or "").strip()}
        for l in (raw.get("links") or [])
        if isinstance(l, dict) and (str(l.get("url") or "").strip() or str(l.get("label") or "").strip())
    ]
    base["skills"] = [str(s).strip() for s in (raw.get("skills") or []) if str(s).strip()]
    base["education"] = [
        {
            "school": str(e.get("school") or "").strip(),
            "degree": str(e.get("degree") or "").strip(),
            "dates": str(e.get("dates") or "").strip(),
            "location": str(e.get("location") or "").strip(),
            "details": str(e.get("details") or "").strip(),
        }
        for e in (raw.get("education") or [])
        if isinstance(e, dict)
    ]
    base["experience"] = [
        {
            "role": str(e.get("role") or "").strip(),
            "company": str(e.get("company") or "").strip(),
            "location": str(e.get("location") or "").strip(),
            "dates": str(e.get("dates") or "").strip(),
            "bullets": [str(b).strip() for b in (e.get("bullets") or []) if str(b).strip()],
        }
        for e in (raw.get("experience") or [])
        if isinstance(e, dict)
    ]
    base["projects"] = [
        {
            "name": str(p.get("name") or "").strip(),
            "tech": str(p.get("tech") or "").strip(),
            "dates": str(p.get("dates") or "").strip(),
            "link": str(p.get("link") or "").strip(),
            "bullets": [str(b).strip() for b in (p.get("bullets") or []) if str(b).strip()],
        }
        for p in (raw.get("projects") or [])
        if isinstance(p, dict)
    ]
    base["certifications"] = [
        {
            "name": str(c.get("name") or "").strip(),
            "issuer": str(c.get("issuer") or "").strip(),
            "date": str(c.get("date") or "").strip(),
            "url": str(c.get("url") or "").strip(),
        }
        for c in (raw.get("certifications") or [])
        if isinstance(c, dict)
    ]
    return base


async def parse_uploaded_cv(filename: str, content: bytes) -> dict[str, Any]:
    """Extract text from an uploaded CV file and parse it into profile JSON."""
    raw_text, embedded_urls = extract_text_and_links_from_cv_bytes(filename, content)
    status = get_ai_status()

    if not status["configured"]:
        profile = _parse_cv_locally(raw_text, embedded_urls)
        return {
            "filename": filename,
            "raw_text_length": len(raw_text),
            "profile": profile,
            "mode": "local",
            "notice": (
                f"Extracted text from '{filename}' using local parsing (no AI API key in backend/.env). "
                "Review the extracted fields before saving or generating."
            ),
        }

    system_prompt = (
        "You extract structured resume/CV data into JSON.\n"
        "CRITICAL RULES:\n"
        "1. ONLY extract facts explicitly present in the provided CV text and hyperlinks.\n"
        "2. NEVER invent, guess, or embellish skills, employers, projects, dates, metrics, or links.\n"
        "3. Leave missing string fields as \"\" and missing arrays as [].\n"
        "4. Return ONLY valid JSON matching the exact schema requested."
    )
    user_prompt = json.dumps(
        {
            "task": "Extract the candidate's CV into structured JSON.",
            "cv_text": raw_text[:18000],
            "embedded_links": embedded_urls[:15],
            "required_json_schema": {
                "name": "string",
                "title": "string",
                "email": "string",
                "phone": "string",
                "location": "string",
                "photo_url": "",
                "links": [{"label": "string", "url": "string"}],
                "summary": "string",
                "skills": ["string"],
                "experience": [
                    {
                        "role": "string",
                        "company": "string",
                        "location": "string",
                        "dates": "string",
                        "bullets": ["string"],
                    }
                ],
                "projects": [
                    {
                        "name": "string",
                        "tech": "string",
                        "dates": "string",
                        "link": "string",
                        "bullets": ["string"],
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
        },
        ensure_ascii=False,
    )

    try:
        if status["provider"] == "gemini":
            raw_json = await _call_gemini(system_prompt, user_prompt, status["model"])
        else:
            raw_json = await _call_openai(system_prompt, user_prompt, status["model"])
        profile = normalize_profile_dict(raw_json)
        return {
            "filename": filename,
            "raw_text_length": len(raw_text),
            "profile": profile,
            "mode": status["provider"],
            "notice": (
                f"Extracted '{filename}' with {status['provider'].title()} ({status['model']}). "
                "Please double-check the parsed details."
            ),
        }
    except Exception as exc:
        profile = _parse_cv_locally(raw_text, embedded_urls)
        return {
            "filename": filename,
            "raw_text_length": len(raw_text),
            "profile": profile,
            "mode": "local",
            "notice": (
                f"AI parsing failed: {describe_ai_error(exc)} "
                f"Used local parser on '{filename}' instead — please review the extracted fields."
            ),
        }
