import json
from concurrent.futures import ThreadPoolExecutor

import main
import pytest
from gmail import DeliveryUncertainError
from storage import StorageError


def payload(**extra):
    return {
        "company": "Acme", "role": "Dev", "date": "2026-01-02", "cv": {"name": "T"},
        "email": {"to": "hr@example.com", "subject": "s", "body": "b"}, **extra,
    }


def stored():
    return json.loads(main.APPLICATIONS_PATH.read_text(encoding="utf-8"))


def pdfs():
    return sorted(p.name for p in main.OUTPUTS_DIR.iterdir())


@pytest.fixture
def mailbox(monkeypatch):
    sent = []

    def fake_send(**kwargs):
        sent.append(kwargs)
        return {"sent": True}

    monkeypatch.setattr(main, "send_application_email", fake_send)
    return sent


@pytest.mark.parametrize("content", ['[{"id": "old"}', '{"id": "old"}', ""])
def test_damaged_history_is_never_overwritten(client, content):
    main.APPLICATIONS_PATH.write_text(content, encoding="utf-8")
    response = client.post("/api/applications", json=payload(), headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 500
    assert "has not been changed" in response.json()["detail"]
    assert response.headers["access-control-allow-origin"]  # so the browser can show it
    assert main.APPLICATIONS_PATH.read_text(encoding="utf-8") == content
    assert pdfs() == []


def test_damaged_profile_is_reported(client):
    main.PROFILE_PATH.write_text("{oops", encoding="utf-8")
    assert client.get("/api/profile").status_code == 500


def test_simultaneous_saves_are_all_kept(client):
    with ThreadPoolExecutor(20) as pool:
        codes = list(pool.map(lambda i: client.post("/api/applications", json=payload(role=f"r{i}")).status_code, range(20)))
    assert codes == [200] * 20
    assert {a["role"] for a in stored()} == {f"r{i}" for i in range(20)}
    assert sorted(a["pdf_filename"] for a in stored()) == pdfs()
    assert len(pdfs()) == 20


def test_save_twice_then_send_is_one_entry(client, mailbox):
    first = client.post("/api/applications", json=payload()).json()
    client.patch(f"/api/applications/{first['id']}", json={"status": "Interview"})
    client.post("/api/applications", json=payload(role="Edited", application_id=first["id"]))
    result = client.post("/api/send-email", json=payload(role="Edited", application_id=first["id"])).json()
    assert result["sent"] and len(mailbox) == 1
    (record,) = stored()
    assert record["id"] == first["id"]
    assert record["role"] == "Edited"
    assert record["status"] == "Interview"
    assert record["email_sent"] and record["email_status"] == "sent"
    assert pdfs() == [record["pdf_filename"]]
    assert mailbox[0]["attachment_filename"] == "acme-2026-01-02.pdf"


def test_sending_again_keeps_the_first_sent_record(client, mailbox):
    first = client.post("/api/send-email", json=payload()).json()["application"]
    client.post("/api/send-email", json=payload(application_id=first["id"]))
    assert len(stored()) == 2 and stored()[0] == first


def test_nothing_is_sent_when_the_record_cannot_be_saved(client, mailbox, monkeypatch):
    def fail(_apps):
        raise StorageError("disk full")

    monkeypatch.setattr(main, "_write_applications", fail)
    assert client.post("/api/send-email", json=payload()).status_code == 500
    assert mailbox == [] and pdfs() == []


def test_storage_failure_after_sending_still_reports_sent(client, mailbox, monkeypatch):
    def fail(*_args):
        raise StorageError("locked")

    monkeypatch.setattr(main, "_replace_application", fail)
    response = client.post("/api/send-email", json=payload())
    assert response.status_code == 200
    assert response.json()["sent"] is True and "locked" in response.json()["warning"]
    assert len(stored()) == 1


@pytest.mark.parametrize("error, code", [(RuntimeError("login"), 503), (ValueError("bad"), 400), (KeyError("x"), 500)])
def test_failed_send_rolls_back(client, monkeypatch, error, code):
    saved = client.post("/api/applications", json=payload()).json()
    before, files = stored(), pdfs()

    def fail(**_kwargs):
        raise error

    monkeypatch.setattr(main, "send_application_email", fail)
    assert client.post("/api/send-email", json=payload()).status_code == code
    assert client.post("/api/send-email", json=payload(application_id=saved["id"])).status_code == code
    assert stored() == before and pdfs() == files


def test_uncertain_send_is_kept_and_flagged(client, monkeypatch):
    def drop(**_kwargs):
        raise DeliveryUncertainError("Check your Sent folder")

    monkeypatch.setattr(main, "send_application_email", drop)
    body = client.post("/api/send-email", json=payload()).json()
    assert body["sent"] is False and "Sent folder" in body["warning"]
    assert stored()[0]["email_status"] == "unconfirmed"


def test_delete_removes_record_and_pdf(client):
    record = client.post("/api/applications", json=payload()).json()
    assert client.delete(f"/api/applications/{record['id']}").status_code == 200
    assert stored() == [] and pdfs() == []


def test_download_name_is_visible_to_the_browser(client):
    response = client.post("/api/preview-pdf", json={"company": "Acme", "date": "2026-01-02", "cv": {}}, headers={"Origin": "http://localhost:5173"})
    assert "content-disposition" in response.headers["access-control-expose-headers"].lower()
    assert "acme-2026-01-02.pdf" in response.headers["content-disposition"]


def test_generate_accepts_null_lists(client):
    response = client.post("/api/generate", json={"job_description": "Python developer", "cv_profile": {"name": "T", "skills": None}})
    assert response.status_code == 200
