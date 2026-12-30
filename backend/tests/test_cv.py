import io

import cv
import pytest
from pypdf import PdfReader


def read(data):
    return PdfReader(io.BytesIO(cv.build_cv_pdf_bytes(data)))


def needs_unicode_font():
    if not any(cv._load_font_set(i) for i in range(len(cv.UNICODE_FONT_FILES))):
        pytest.skip("no Unicode font installed")


def test_plain_cv_keeps_helvetica():
    assert cv._pick_fonts({"name": "José", "summary": "• fine – ok"}) == cv.BUILTIN_FONTS


def test_non_latin_names_have_real_glyphs():
    needs_unicode_font()
    page = read({"name": "Łukasz Dvořák Иван", "title": "Žižka"}).pages[0]
    text = page.extract_text()
    assert "Łukasz Dvořák Иван" in text and "Žižka" in text


def test_arabic_and_urdu_are_joined_and_every_glyph_exists():
    needs_unicode_font()
    sample = {"name": "محمد", "summary": "تجربہ کار سافٹ ویئر انجینئر " * 20}
    fonts = cv._pick_fonts(sample)
    index = int(fonts.regular.split("-")[0][2:])
    shaped = cv._shape(sample["name"] + sample["summary"])
    assert shaped != sample["name"] + sample["summary"]
    assert not {ord(c) for c in shaped} - cv._load_font_set(index)[1]
    assert len(read(sample).pages) == 1


def test_right_to_left_lines_break_in_reading_order_and_never_rewrap():
    needs_unicode_font()
    fonts = cv._pick_fonts({"name": "محمد"})
    style = cv.ParagraphStyle("t", fontName=fonts.regular, fontSize=10)
    for width in range(80, 500, 7):
        paragraph = cv._block("אחד שתיים שלוש ארבע חמש " * 8, style, width)
        intended = paragraph.text.count("<br/>") + 1
        paragraph.wrap(width - 2 * cv.FRAME_PADDING, 5000)
        assert len(paragraph.blPara.lines) == intended
        # First word of the text, reversed for display, ends the first line
        assert paragraph.text.split("<br/>")[0].endswith("דחא")


@pytest.mark.parametrize("url", ['https://x.com/"a', "https://x.com/?a=1&b=2", "https://x.com/<b>'"])
def test_odd_links_do_not_crash(url):
    page = read({
        "name": "T", "email": 'a"b@x.com', "links": [{"label": "l", "url": url}],
        "projects": [{"name": "p", "link": url}], "certifications": [{"name": "c", "url": url}],
    }).pages[0]
    uris = [a.get_object()["/A"]["/URI"] for a in page["/Annots"]]
    assert uris.count(url.replace('"', "%22")) == 3


def test_page_count_is_reported(client):
    long_cv = {"name": "T", "experience": [{"role": "r", "company": "c", "bullets": ["word " * 40] * 5}] * 8}
    assert client.post("/api/check-pdf", json={"cv": long_cv}).json() == {"pages": len(read(long_cv).pages)}
    assert cv.build_cv_pdf(long_cv)[1] == 2
    assert client.post("/api/check-pdf", json={"cv": {"name": "T"}}).json() == {"pages": 1}
