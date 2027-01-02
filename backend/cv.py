"""ATS-friendly PDF CV generator using ReportLab. Fits one page whenever it can."""

from __future__ import annotations

import io
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, NamedTuple
from xml.sax.saxutils import escape

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFError, TTFont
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


class FontSet(NamedTuple):
    regular: str
    bold: str
    italic: str


BUILTIN_FONTS = FontSet("Helvetica", "Helvetica-Bold", "Helvetica-Oblique")

# Fonts used only when the CV has characters Helvetica cannot draw. (regular, bold, italic)
_WIN_FONTS = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
_MAC_FONTS = Path("/System/Library/Fonts/Supplemental")
_LINUX_FONTS = Path("/usr/share/fonts/truetype")
UNICODE_FONT_FILES = [
    (_WIN_FONTS / "arial.ttf", _WIN_FONTS / "arialbd.ttf", _WIN_FONTS / "ariali.ttf"),
    (_WIN_FONTS / "segoeui.ttf", _WIN_FONTS / "segoeuib.ttf", _WIN_FONTS / "segoeuii.ttf"),
    (_WIN_FONTS / "msyh.ttc", _WIN_FONTS / "msyhbd.ttc", _WIN_FONTS / "msyh.ttc"),
    (_MAC_FONTS / "Arial.ttf", _MAC_FONTS / "Arial Bold.ttf", _MAC_FONTS / "Arial Italic.ttf"),
    (_MAC_FONTS / "Arial Unicode.ttf",) * 3,
    (
        _LINUX_FONTS / "dejavu/DejaVuSans.ttf",
        _LINUX_FONTS / "dejavu/DejaVuSans-Bold.ttf",
        _LINUX_FONTS / "dejavu/DejaVuSans-Oblique.ttf",
    ),
    (
        _LINUX_FONTS / "liberation/LiberationSans-Regular.ttf",
        _LINUX_FONTS / "liberation/LiberationSans-Bold.ttf",
        _LINUX_FONTS / "liberation/LiberationSans-Italic.ttf",
    ),
    # Has the Urdu letters DejaVu lacks. Its italic file does not, so reuse the regular one.
    (
        _LINUX_FONTS / "freefont/FreeSerif.ttf",
        _LINUX_FONTS / "freefont/FreeSerifBold.ttf",
        _LINUX_FONTS / "freefont/FreeSerif.ttf",
    ),
]

# ReportLab page frames pad their content by this much on each side
FRAME_PADDING = 6

RTL_RE = re.compile(r"[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff]")


@lru_cache(maxsize=None)
def _load_font_set(index: int) -> tuple[FontSet, frozenset[int]] | None:
    """Register one font family; return its names and the characters it can draw."""
    paths = UNICODE_FONT_FILES[index]
    if not paths[0].exists():
        return None
    names: list[str] = []
    glyphs: frozenset[int] = frozenset()
    try:
        for style, path in zip(("Regular", "Bold", "Italic"), paths):
            font = TTFont(f"CV{index}-{style}", str(path if path.exists() else paths[0]))
            pdfmetrics.registerFont(font)
            names.append(font.fontName)
            if style == "Regular":
                glyphs = frozenset(font.face.charToGlyph)
    except (TTFError, OSError):
        return None
    return FontSet(*names), glyphs


def _all_text(value: Any) -> str:
    if isinstance(value, dict):
        return " ".join(_all_text(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return " ".join(_all_text(v) for v in value)
    return str(value or "")


def _pick_fonts(cv: dict[str, Any]) -> FontSet:
    """Keep Helvetica when it covers the CV, else use the installed font with the best coverage."""
    text = _all_text(cv)
    try:
        text.encode("cp1252")
        return BUILTIN_FONTS
    except UnicodeEncodeError:
        pass
    needed = {ord(ch) for ch in _shape(text) if ch.isprintable()}
    best = BUILTIN_FONTS
    fewest_missing: int | None = None
    for index in range(len(UNICODE_FONT_FILES)):
        loaded = _load_font_set(index)
        if loaded is None:
            continue
        missing = len(needed - loaded[1])
        if fewest_missing is None or missing < fewest_missing:
            best, fewest_missing = loaded[0], missing
        if missing == 0:
            break
    return best


def _shape(text: str) -> str:
    """Join Arabic-script letters into their connected forms (still in reading order)."""
    return arabic_reshaper.reshape(text) if RTL_RE.search(text) else text


def _is_rtl(text: str) -> bool:
    """True when the first letter with a direction is right-to-left."""
    for ch in text:
        if RTL_RE.match(ch):
            return True
        if ch.isalpha():
            return False
    return False


def _esc(text: Any) -> str:
    """Escape a short, single-line piece of text for ReportLab markup."""
    clean = str(text or "").strip()
    if RTL_RE.search(clean):
        clean = get_display(_shape(clean))
    return escape(clean)


def _attr(url: str) -> str:
    """Escape a URL for use inside a double-quoted markup attribute."""
    return escape(url, {'"': "%22"})


def _block(text: str, style: ParagraphStyle, width: float) -> Paragraph:
    """A paragraph of plain text that wraps correctly in either writing direction."""
    if not RTL_RE.search(text):
        return Paragraph(escape(text), style)
    # Lines must be broken in reading order first, and only then reordered for display
    rtl = _is_rtl(text)
    usable = width - 2 * FRAME_PADDING - style.leftIndent - 1
    lines = simpleSplit(_shape(text), style.fontName, style.fontSize, usable)
    markup = "<br/>".join(
        escape(get_display(line, base_dir="R" if rtl else "L")) for line in lines
    )
    if rtl:
        style = ParagraphStyle(
            f"{style.name}RTL", parent=style, alignment=TA_RIGHT, leftIndent=0, firstLineIndent=0
        )
    return Paragraph(markup, style)


def _safe_url(url: str) -> str:
    u = str(url or "").strip()
    if not u:
        return ""
    if u.startswith(("http://", "https://", "mailto:")):
        return u
    return f"https://{u}"


def _build_story(cv: dict[str, Any], scale: dict[str, float], content_width: float, fonts: FontSet) -> list[Any]:
    name_size = scale["name_size"]
    title_size = scale["title_size"]
    section_size = scale["section_size"]
    body_size = scale["body_size"]
    leading = scale["leading"]
    section_gap = scale["section_gap"]
    item_gap = scale["item_gap"]

    s_name = ParagraphStyle(
        "Name",
        fontName=fonts.bold,
        fontSize=name_size,
        leading=name_size + 3,
        textColor=INK,
        spaceAfter=1.5,
    )
    s_title = ParagraphStyle(
        "Title",
        fontName=fonts.regular,
        fontSize=title_size,
        leading=title_size + 2.5,
        textColor=MUTED,
        spaceAfter=3,
    )
    s_contact = ParagraphStyle(
        "Contact",
        fontName=fonts.regular,
        fontSize=body_size - 0.5,
        leading=leading - 0.5,
        textColor=MUTED,
        spaceAfter=4,
    )
    s_section = ParagraphStyle(
        "Section",
        fontName=fonts.bold,
        fontSize=section_size,
        leading=section_size + 2.5,
        textColor=ACCENT,
        spaceBefore=section_gap,
        spaceAfter=2,
    )
    s_body = ParagraphStyle(
        "Body",
        fontName=fonts.regular,
        fontSize=body_size,
        leading=leading,
        textColor=INK,
        alignment=TA_LEFT,
    )
    s_item_left = ParagraphStyle(
        "ItemLeft",
        fontName=fonts.bold,
        fontSize=body_size + 0.3,
        leading=leading + 0.5,
        textColor=INK,
        alignment=TA_LEFT,
    )
    s_item_right = ParagraphStyle(
        "ItemRight",
        fontName=fonts.regular,
        fontSize=body_size - 0.4,
        leading=leading,
        textColor=MUTED,
        alignment=TA_RIGHT,
    )
    s_sub = ParagraphStyle(
        "Sub",
        fontName=fonts.italic,
        fontSize=body_size - 0.4,
        leading=leading,
        textColor=MUTED,
        spaceAfter=1.5,
    )
    s_bullet = ParagraphStyle(
        "Bullet",
        fontName=fonts.regular,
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
        contact_parts.append(f'<a href="mailto:{_attr(str(cv["email"]).strip())}" color="{LINK_COLOR}">{email}</a>')
    if cv.get("phone"):
        contact_parts.append(_esc(cv["phone"]))
    for link in cv.get("links", []) or []:
        url = _safe_url(link.get("url", ""))
        label = _esc(link.get("label") or url)
        if url:
            contact_parts.append(f'<a href="{_attr(url)}" color="{LINK_COLOR}">{label}</a>')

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
        story.append(_block(summary, s_body, content_width))

    # Skills
    skills = [str(s).strip() for s in cv.get("skills", []) or [] if str(s).strip()]
    if skills:
        add_section_heading("SKILLS")
        story.append(_block("  •  ".join(skills), s_body, content_width))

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
                    story.append(_block(f"• {b_txt}", s_bullet, content_width))

    # Projects
    projects = cv.get("projects", []) or []
    if projects:
        add_section_heading("PROJECTS")
        for idx, proj in enumerate(projects):
            if idx > 0:
                story.append(Spacer(1, item_gap))
            name = _esc(proj.get("name"))
            link = _safe_url(proj.get("link", ""))
            tech = str(proj.get("tech") or "").strip()
            if link:
                left = f'{name} &nbsp;<a href="{_attr(link)}" color="{LINK_COLOR}"><font size="{body_size - 1}">[Link]</font></a>'
            else:
                left = name
            story.append(row_header(left, str(proj.get("dates") or "")))
            if tech:
                story.append(_block(tech, s_sub, content_width))
            for bullet in proj.get("bullets", []) or []:
                b_txt = str(bullet).strip()
                if b_txt:
                    story.append(_block(f"• {b_txt}", s_bullet, content_width))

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
                story.append(_block(" | ".join(sub_parts), s_body, content_width))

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
                line = f'{line} <a href="{_attr(url)}" color="{LINK_COLOR}">[Credential]</a>'
            if line:
                story.append(Paragraph(f"• {line}", s_bullet))

    return story


def _render_once(cv: dict[str, Any], scale: dict[str, float], fonts: FontSet) -> tuple[bytes, int]:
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
    story = _build_story(cv, scale, content_width, fonts)
    doc.build(story, onFirstPage=_count_page, onLaterPages=_count_page)
    return buf.getvalue(), page_count


def build_cv_pdf(cv: dict[str, Any]) -> tuple[bytes, int]:
    """Render a CV to PDF. Returns (bytes, page count).

    Text shrinks to fit one page, down to a readable minimum. If it still does not
    fit, the largest text size that gives the fewest pages is used.
    """
    scales = [
        {"margin_x": 0.55, "margin_y": 0.48, "name_size": 19, "title_size": 10.5, "section_size": 9.5, "body_size": 9.2, "leading": 12.2, "section_gap": 8.0, "item_gap": 5.0},
        {"margin_x": 0.50, "margin_y": 0.42, "name_size": 18, "title_size": 10.0, "section_size": 9.0, "body_size": 8.7, "leading": 11.4, "section_gap": 6.5, "item_gap": 4.0},
        {"margin_x": 0.45, "margin_y": 0.36, "name_size": 16.5, "title_size": 9.5, "section_size": 8.5, "body_size": 8.2, "leading": 10.5, "section_gap": 5.2, "item_gap": 3.0},
        {"margin_x": 0.38, "margin_y": 0.32, "name_size": 15.5, "title_size": 9.0, "section_size": 8.0, "body_size": 7.6, "leading": 9.6, "section_gap": 4.2, "item_gap": 2.4},
    ]

    fonts = _pick_fonts(cv)
    best: tuple[bytes, int] | None = None
    for scale in scales:
        pdf_bytes, pages = _render_once(cv, scale, fonts)
        if best is None or pages < best[1]:
            best = (pdf_bytes, pages)
        if pages <= 1:
            break
    assert best is not None
    return best


def build_cv_pdf_bytes(cv: dict[str, Any]) -> bytes:
    return build_cv_pdf(cv)[0]
