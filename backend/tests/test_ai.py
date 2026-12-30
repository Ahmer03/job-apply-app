import asyncio
import json

import ai
import cv_parser
import httpx
import pytest

PROFILE = {
    "name": "T", "title": "Developer", "email": "t@example.com", "summary": "Python developer.",
    "skills": ["Python", "PostgreSQL"],
    "experience": [
        {"role": "Dev", "company": "A", "dates": "2020", "bullets": ["Built 12 APIs"]},
        {"role": "Dev", "company": "A", "dates": "2023", "bullets": ["Led releases"]},
        {"role": "Dev", "company": "B", "dates": "2021", "bullets": ["Fixed bugs"]},
    ],
    "projects": [],
}
REAL_CLIENT = httpx.AsyncClient


def generate(monkeypatch, reply, jd="Python developer wanted"):
    async def fake(*_args):
        return reply

    monkeypatch.setenv("GEMINI_API_KEY", "FAKEKEY123")
    monkeypatch.setattr(ai, "_call_gemini", fake)
    return asyncio.run(ai.generate_application(PROFILE, jd))


def test_api_key_stays_out_of_url_and_errors(monkeypatch):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(429, json={})

    monkeypatch.setenv("GEMINI_API_KEY", "FAKEKEY123")
    monkeypatch.setattr(ai, "RETRY_DELAYS", (0, 0))
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: REAL_CLIENT(transport=httpx.MockTransport(handler), **kw))
    generated = asyncio.run(ai.generate_application(PROFILE, "Python developer wanted"))
    parsed = asyncio.run(cv_parser.parse_uploaded_cv("cv.txt", b"Jane Doe\nSkills\nPython, SQL, Docker"))
    for result in (generated, parsed):
        assert "FAKEKEY123" not in str(result) and "429" in result["notice"]
    assert len(requests) == 2
    for request in requests:
        assert "FAKEKEY123" not in str(request.url)
        assert request.headers["x-goog-api-key"] == "FAKEKEY123"


def test_invented_claims_and_missing_jobs_are_flagged(monkeypatch):
    result = generate(monkeypatch, {
        "role": "Dev",
        "cv": {
            "title": "Principal Architect", "summary": "10 years of Kubernetes", "skills": ["Python", "Rust"],
            "experience": [
                {"role": "Dev", "company": "A", "dates": "2023", "bullets": ["Cut AWS costs 90%"]},
                {"role": "CTO", "company": "Invented", "bullets": ["x"]},
            ],
        },
        "email": {"subject": "Hi", "body": "I know Terraform."},
    })
    text = " ".join(result["warnings"])
    for expected in ("Principal Architect", "10", "kubernetes", "90", "aws", "terraform", "Dev at B", "Dev at A"):
        assert expected in text
    assert [e["dates"] for e in result["cv"]["experience"]] == ["2023"]
    assert result["cv"]["skills"] == ["Python"]
    assert "verified" not in result["notice"]
    assert {"Title", "Summary", "Dev at A"} == {c["section"] for c in result["changes"]}
    assert not any(key.startswith("_") for key in result)


def test_honest_rewording_raises_no_warnings(monkeypatch):
    jobs = [dict(e) for e in PROFILE["experience"]]
    jobs[0]["bullets"] = ["Designed 12 APIs with Python and Postgres"]
    result = generate(monkeypatch, {
        "role": "Dev",
        "cv": {"title": "Developer", "summary": "Python developer.", "skills": ["Python"], "experience": jobs},
        "email": {"subject": "Job 4411", "body": "Hello, I am applying for job 4411."},
    }, jd="Python developer wanted, job 4411")
    assert result["warnings"] == []
    assert len(result["cv"]["experience"]) == 3 and len(result["changes"]) == 1


def test_empty_ai_email_falls_back_to_a_draft(monkeypatch):
    assert "Dear Hiring Team" in generate(monkeypatch, {"role": "Dev", "cv": {}, "email": None})["email"]["body"]


@pytest.mark.parametrize("term, text", [
    ("go", "Go the extra mile."), ("go", "Ready to go, always."), ("go", "Own our Go-to-market plan"),
    ("go", "You like to\nGo above and beyond"), ("rest", "help the rest of the team"), ("rest", "Get some rest"),
    ("express", "express ideas clearly"), ("express", "Express yourself"), ("express", "American Express, Visa"),
    ("shell", "come out of your shell"), ("java", "JavaScript"),
])
def test_everyday_words_are_not_skills(term, text):
    assert not ai._mentions_term(term, text)


@pytest.mark.parametrize("term, text", [
    ("go", "Python, Go, Rust"), ("go", "Go developer"), ("go", "experience with Go."), ("go", "- Go\n- Rust"),
    ("rest", "Build REST APIs"), ("rest", "RESTful services"), ("rest", "rest api"),
    ("express", "Node/Express"), ("express", "Express.js"), ("shell", "shell scripting"), ("shell", "Bash/Shell"),
    ("c++", "C++ developer"), ("python", "PYTHON"),
])
def test_real_skills_are_found(term, text):
    assert ai._mentions_term(term, text)


def test_ats_counts_a_listed_skill_on_both_sides():
    result = ai._compute_ats_match({"skills": ["Go", "Python"]}, "Go developer. Help the rest of the team, express ideas.")
    assert result == {"score": 100, "matched": ["go"], "missing": []}


def call_gemini(monkeypatch, replies):
    """Run a real generation against scripted HTTP replies; returns (result, requests)."""
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        status, text = replies[min(len(requests), len(replies)) - 1]
        parts = [{"text": "thinking...", "thought": True}, {"text": text}]
        return httpx.Response(status, json={"candidates": [{"content": {"parts": parts}}]})

    monkeypatch.setenv("GEMINI_API_KEY", "FAKEKEY123")
    monkeypatch.setattr(ai, "RETRY_DELAYS", (0, 0))
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: REAL_CLIENT(transport=httpx.MockTransport(handler), **kw))
    return asyncio.run(ai.generate_application(PROFILE, "Python developer wanted")), requests


GOOD = json.dumps({"company": "", "role": "Dev", "cv": {}, "email": {"subject": "s", "body": "b"}})


def test_overload_and_broken_json_are_retried(monkeypatch):
    result, requests = call_gemini(monkeypatch, [(503, ""), (200, '{"role": "Dev", cv: {}}'), (200, GOOD)])
    assert result["mode"] == "gemini" and len(requests) == 3


def test_gives_up_after_three_attempts(monkeypatch):
    result, requests = call_gemini(monkeypatch, [(503, "")])
    assert result["mode"] == "local" and "overloaded" in result["notice"] and len(requests) == 3


def test_configuration_errors_are_not_retried(monkeypatch):
    result, requests = call_gemini(monkeypatch, [(404, "")])
    assert "model" in result["notice"] and len(requests) == 1


def test_gemini_is_given_a_strict_schema(monkeypatch):
    _, requests = call_gemini(monkeypatch, [(200, GOOD)])
    schema = requests[0]["generationConfig"]["responseSchema"]
    assert schema["required"] == ["company", "role", "cv", "email"]
    assert schema["properties"]["cv"]["properties"]["skills"] == {"type": "ARRAY", "items": {"type": "STRING"}}


SENDER = {"name": "JANE DOE", "phone": "123", "email": "j@example.com", "links": [
    {"url": "https://github.com/jane"}, {"url": "https://github.com/jane/project"},
]}
SIGNATURE = "Kind regards,\nJane Doe\n123 | j@example.com\nhttps://github.com/jane"


@pytest.mark.parametrize("email", [
    {"greeting": "Dear Sara", "paragraphs": ["One.", "Two."]},
    {"greeting": "Dear Sara,", "paragraphs": ["Dear Sara,", "One.", " Two.\n", "Sincerely,\nJane"]},
])
def test_email_layout_is_always_the_same(email):
    assert ai._build_ai_email(email, SENDER) == f"Dear Hiring Team,\n\nOne.\n\nTwo.\n\n{SIGNATURE}"


def test_email_written_as_one_body_is_still_laid_out():
    body = ai._build_ai_email({"body": "Hello Team,\n\nOne.\n\nBest regards,\nJane"}, SENDER)
    assert body == f"Dear Hiring Team,\n\nOne.\n\n{SIGNATURE}"


def test_paragraph_starting_like_a_sign_off_is_kept():
    body = ai._build_ai_email({"paragraphs": ["Best practices in testing matter to me."]}, SENDER)
    assert "Best practices" in body
