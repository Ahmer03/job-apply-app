"""ATS-friendly, single-page PDF CV generator using ReportLab."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Calm, professional slate palette (high contrast, clean for print & ATS)
INK = colors.HexColor("#1E293B")
MUTED = colors.HexColor("#475569")
ACCENT = colors.HexColor("#334155")
RULE = colors.HexColor("#CBD5E1")
LINK_COLOR = "#1D4ED8"


def _esc(text: Any) -> str:
    return escape(str(text or "").strip())


def _safe_url(url: str) -> str:
    u = str(url or "").strip()
    if not u:
        return ""
    if u.startswith(("http://", "https://", "mailto:")):
        return u
    return f"https://{u}"


def _build_story(cv: dict[str, Any], scale: dict[str, float], content_width: float) -> list[Any]:
    name_size = scale["name_size"]
    title_size = scale["title_size"]
    section_size = scale["section_size"]
    body_size = scale["body_size"]
    leading = scale["leading"]
    section_gap = scale["section_gap"]
    item_gap = scale["item_gap"]

    s_name = ParagraphStyle(
        "Name",
        fontName="Helvetica-Bold",
        fontSize=name_size,
        leading=name_size + 3,
        textColor=INK,
        spaceAfter=1.5,
    )
    s_title = ParagraphStyle(
        "Title",
        fontName="Helvetica",
        fontSize=title_size,
        leading=title_size + 2.5,
        textColor=MUTED,
        spaceAfter=3,
    )
    s_contact = ParagraphStyle(
        "Contact",
        fontName="Helvetica",
        fontSize=body_size - 0.5,
        leading=leading - 0.5,
        textColor=MUTED,
        spaceAfter=4,
    )
    s_section = ParagraphStyle(
        "Section",
        fontName="Helvetica-Bold",
        fontSize=section_size,
        leading=section_size + 2.5,
        textColor=ACCENT,
        spaceBefore=section_gap,
        spaceAfter=2,
    )
    s_body = ParagraphStyle(
        "Body",
        fontName="Helvetica",
        fontSize=body_size,
        leading=leading,
        textColor=INK,
        alignment=TA_LEFT,
    )
    s_item_left = ParagraphStyle(
        "ItemLeft",
        fontName="Helvetica-Bold",
        fontSize=body_size + 0.3,
        leading=leading + 0.5,
        textColor=INK,
        alignment=TA_LEFT,
    )
    s_item_right = ParagraphStyle(
        "ItemRight",
        fontName="Helvetica",
        fontSize=body_size - 0.4,
        leading=leading,
        textColor=MUTED,
        alignment=TA_RIGHT,
    )
    s_sub = ParagraphStyle(
        "Sub",
        fontName="Helvetica-Oblique",
        fontSize=body_size - 0.4,
        leading=leading,
        textColor=MUTED,
        spaceAfter=1.5,
    )
    s_bullet = ParagraphStyle(
        "Bullet",
        fontName="Helvetica",
        fontSize=body_size,
        leading=leading,
        textColor=INK,
        leftIndent=10,
        firstLineIndent=-6,
        spaceAfter=1.2,
    )

    story: list[Any] = []

    # Header (pure text, ATS-safe)
    story.append(Paragraph(_esc(cv.get("name") or "Your Name"), s_name))
    if cv.get("title"):
        story.append(Paragraph(_esc(cv.get("title")), s_title))

    contact_parts: list[str] = []
    if cv.get("location"):
        contact_parts.append(_esc(cv["location"]))
    if cv.get("email"):
        email = _esc(cv["email"])
        contact_parts.append(f'<a href="mailto:{email}" color="{LINK_COLOR}">{email}</a>')
    if cv.get("phone"):
        contact_parts.append(_esc(cv["phone"]))
    for link in cv.get("links", []) or []:
        url = _safe_url(link.get("url", ""))
        label = _esc(link.get("label") or url)
        if url:
            contact_parts.append(f'<a href="{escape(url)}" color="{LINK_COLOR}">{label}</a>')

    if contact_parts:
        story.append(Paragraph(" &nbsp;|&nbsp; ".join(contact_parts), s_contact))

    story.append(HRFlowable(width="100%", thickness=0.9, color=INK, spaceBefore=1, spaceAfter=2))

    def add_section_heading(label: str) -> None:
        story.append(Paragraph(label, s_section))
        story.append(HRFlowable(width="100%", thickness=0.5, color=RULE, spaceBefore=0, spaceAfter=3))

    def row_header(left_html: str, right_text: str) -> Table:
        tbl = Table(
            [[Paragraph(left_html, s_item_left), Paragraph(_esc(right_text), s_item_right)]],
            colWidths=[content_width * 0.75, content_width * 0.25],
        )
        tbl.setStyle(
            TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ])
        )
        return tbl

    # Summary
    summary = str(cv.get("summary") or "").strip()
    if summary:
        add_section_heading("SUMMARY")
        story.append(Paragraph(_esc(summary), s_body))

    # Skills
    skills = [str(s).strip() for s in cv.get("skills", []) or [] if str(s).strip()]
    if skills:
        add_section_heading("SKILLS")
        story.append(Paragraph(_esc("  •  ".join(skills)), s_body))

    # Experience
    experience = cv.get("experience", []) or []
    if experience:
        add_section_heading("EXPERIENCE")
        for idx, exp in enumerate(experience):
            if idx > 0:
                story.append(Spacer(1, item_gap))
            role = _esc(exp.get("role"))
            company = _esc(exp.get("company"))
            heading = f"{role} — {company}" if role and company else (role or company)
            story.append(row_header(heading, str(exp.get("dates") or "")))
            loc = str(exp.get("location") or "").strip()
            if loc:
                story.append(Paragraph(_esc(loc), s_sub))
            for bullet in exp.get("bullets", []) or []:
                b_txt = str(bullet).strip()
                if b_txt:
                    story.append(Paragraph(f"• {_esc(b_txt)}", s_bullet))

    # Projects
    projects = cv.get("projects", []) or []
    if projects:
        add_section_heading("PROJECTS")
        for idx, proj in enumerate(projects):
            if idx > 0:
                story.append(Spacer(1, item_gap))
            name = _esc(proj.get("name"))
            link = _safe_url(proj.get("link", ""))
            tech = _esc(proj.get("tech"))
            if link:
                left = f'{name} &nbsp;<a href="{escape(link)}" color="{LINK_COLOR}"><font size="{body_size - 1}">[Link]</font></a>'
            else:
                left = name
            story.append(row_header(left, str(proj.get("dates") or "")))
            if tech:
                story.append(Paragraph(tech, s_sub))
            for bullet in proj.get("bullets", []) or []:
                b_txt = str(bullet).strip()
                if b_txt:
                    story.append(Paragraph(f"• {_esc(b_txt)}", s_bullet))

    # Education
    education = cv.get("education", []) or []
    if education:
        add_section_heading("EDUCATION")
        for idx, edu in enumerate(education):
            if idx > 0:
                story.append(Spacer(1, item_gap * 0.8))
            degree = _esc(edu.get("degree"))
            school = _esc(edu.get("school"))
            heading = f"{degree} — {school}" if degree and school else (degree or school)
            story.append(row_header(heading, str(edu.get("dates") or "")))
            sub_parts = [p for p in [str(edu.get("location") or "").strip(), str(edu.get("details") or "").strip()] if p]
            if sub_parts:
                story.append(Paragraph(_esc(" | ".join(sub_parts)), s_body))

    # Certifications
    certifications = cv.get("certifications", []) or []
    if certifications:
        add_section_heading("CERTIFICATIONS")
        for cert in certifications:
            name = _esc(cert.get("name"))
            issuer = _esc(cert.get("issuer"))
            date_str = _esc(cert.get("date"))
            parts = [p for p in [name, issuer] if p]
            line = " — ".join(parts)
            if date_str:
                line = f"{line} ({date_str})" if line else date_str
            url = _safe_url(cert.get("url", ""))
            if url:
                line = f'{line} <a href="{escape(url)}" color="{LINK_COLOR}">[Credential]</a>'
            if line:
                story.append(Paragraph(f"• {line}", s_bullet))

    return story


def _render_once(cv: dict[str, Any], scale: dict[str, float]) -> tuple[bytes, int]:
    buf = io.BytesIO()
    margin_x = scale["margin_x"] * inch
    margin_y = scale["margin_y"] * inch
    page_count = 0

    def _count_page(canvas: Any, doc: Any) -> None:
        nonlocal page_count
        page_count = max(page_count, doc.page)

    doc = SimpleDocTemplate(
        buf,
        pagesize=LETTER,
        leftMargin=margin_x,
        rightMargin=margin_x,
        topMargin=margin_y,
        bottomMargin=margin_y,
        title=f"{cv.get('name', 'CV')} - Resume",
        author=str(cv.get("name") or ""),
    )
    content_width = LETTER[0] - 2 * margin_x
    story = _build_story(cv, scale, content_width)
    doc.build(story, onFirstPage=_count_page, onLaterPages=_count_page)
    return buf.getvalue(), page_count


def build_cv_pdf_bytes(cv: dict[str, Any]) -> bytes:
    """Render a tailored CV JSON dict to single-page ATS-friendly PDF bytes."""
    scales = [
        {"margin_x": 0.55, "margin_y": 0.48, "name_size": 19, "title_size": 10.5, "section_size": 9.5, "body_size": 9.2, "leading": 12.2, "section_gap": 8.0, "item_gap": 5.0},
        {"margin_x": 0.50, "margin_y": 0.42, "name_size": 18, "title_size": 10.0, "section_size": 9.0, "body_size": 8.7, "leading": 11.4, "section_gap": 6.5, "item_gap": 4.0},
        {"margin_x": 0.45, "margin_y": 0.36, "name_size": 16.5, "title_size": 9.5, "section_size": 8.5, "body_size": 8.2, "leading": 10.5, "section_gap": 5.2, "item_gap": 3.0},
        {"margin_x": 0.38, "margin_y": 0.32, "name_size": 15.5, "title_size": 9.0, "section_size": 8.0, "body_size": 7.6, "leading": 9.6, "section_gap": 4.2, "item_gap": 2.4},
    ]

    last_bytes = b""
    for scale in scales:
        pdf_bytes, pages = _render_once(cv, scale)
        last_bytes = pdf_bytes
        if pages <= 1:
            return pdf_bytes
    return last_bytes


def save_cv_pdf(cv: dict[str, Any], output_path: Path) -> Path:
    """Write the generated single-page CV PDF to disk."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_bytes = build_cv_pdf_bytes(cv)
    output_path.write_bytes(pdf_bytes)
    return output_path
