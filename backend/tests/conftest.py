import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import gmail  # noqa: E402
import httpx  # noqa: E402
import main  # noqa: E402
import smtplib  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    """Never touch the real data, .env, mail server or AI providers."""
    data, outputs = tmp_path / "data", tmp_path / "outputs"
    data.mkdir()
    outputs.mkdir()
    monkeypatch.setattr(main, "DATA_DIR", data)
    monkeypatch.setattr(main, "OUTPUTS_DIR", outputs)
    monkeypatch.setattr(main, "PROFILE_PATH", data / "profile.json")
    monkeypatch.setattr(main, "APPLICATIONS_PATH", data / "applications.json")
    for name in ("GEMINI_API_KEY", "OPENAI_API_KEY", "LLM_PROVIDER", "SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(gmail, "_reload_env", lambda: None)

    def blocked(*_args, **_kwargs):
        raise AssertionError("Tests must not use the network")

    monkeypatch.setattr(smtplib, "SMTP", blocked)
    monkeypatch.setattr(smtplib, "SMTP_SSL", blocked)
    monkeypatch.setattr(httpx, "AsyncClient", blocked)


@pytest.fixture
def client():
    return TestClient(main.app, raise_server_exceptions=False)
