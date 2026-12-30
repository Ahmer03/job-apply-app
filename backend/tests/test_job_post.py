import ai
import pytest

XAVOR = """🚀 Ready to start your DevOps journey? ☁️

We're hiring a DevOps Engineer (0–1 year) at Xavor Corporation, onsite in 📍 DHA Phase 6, Lahore.

📩 Send your CV to careers@xavor.com with the subject "DevOps Engineer – Lahore".
"""


def test_headline_is_not_the_role():
    result = ai._tailor_locally({"name": "T"}, XAVOR, "careers@xavor.com", "")
    assert (result["role"], result["company"]) == ("DevOps Engineer", "Xavor Corporation")
    assert result["email"]["subject"] == "DevOps Engineer – Lahore"
    assert "apply for the DevOps Engineer position at Xavor Corporation." in result["email"]["body"]
    assert ai._compute_ats_match(result["cv"], XAVOR)["score"] is None


@pytest.mark.parametrize("text, role, company", [
    ("Full-Stack Software Engineer — Brightpath Labs\nAbout the role:", "Full-Stack Software Engineer", "Brightpath Labs"),
    ("Company: Acme\nRole: QA Lead", "QA Lead", "Acme"),
    ("🚀 We're Hiring | IT Support Engineer", "IT Support Engineer", ""),
    ("QA Engineer at Acme", "QA Engineer", "Acme"),
    ("DevOps Intern\nMust know Docker", "DevOps Intern", ""),
    ("Hello!\nWe are looking for a skilled IT Support Engineer to join our team.", "IT Support Engineer", ""),
    ("Join us!\nWe are seeking a motivated Data Analyst for our Lahore office.", "Data Analyst", ""),
    ("Big news!\nWe're hiring: Senior QA Engineer @ Acme Labs. Apply now", "Senior QA Engineer", "Acme Labs"),
    ('Great news!\nEmail us with subject line: "QA Tester - Karachi"', "QA Tester", ""),
])
def test_role_and_company(text, role, company):
    assert ai._extract_company_and_role(text) == (company, role)


@pytest.mark.parametrize("text, subject", [
    ('use the subject "DevOps – [Your Name]"', "DevOps – Jane"),
    ("with subject line: “QA Intern”.", "QA Intern"),
    ('with the subject "[Position] application"', ""),
    ("No subject given", ""),
])
def test_requested_subject(text, subject):
    assert ai._extract_requested_subject(text, "Jane") == subject
