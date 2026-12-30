import smtplib

import gmail
import pytest


class FakeServer:
    send_error = login_error = quit_error = None

    def __init__(self, *_args, **_kwargs):
        pass

    def login(self, *_args):
        if self.login_error:
            raise self.login_error

    def send_message(self, _msg):
        if self.send_error:
            raise self.send_error

    def quit(self):
        if self.quit_error:
            raise self.quit_error

    def close(self):
        pass


def send(monkeypatch, **errors):
    monkeypatch.setenv("SMTP_USER", "me@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "secret")
    monkeypatch.setattr(smtplib, "SMTP_SSL", type("Server", (FakeServer,), errors))
    return gmail.send_application_email("hr@example.com", "s", "b", b"%PDF", "cv.pdf")


def test_error_on_quit_does_not_look_like_a_failed_send(monkeypatch):
    assert send(monkeypatch, quit_error=TimeoutError())["sent"]


@pytest.mark.parametrize("error", [TimeoutError(), ConnectionResetError(), smtplib.SMTPServerDisconnected()])
def test_lost_connection_is_uncertain(monkeypatch, error):
    with pytest.raises(gmail.DeliveryUncertainError):
        send(monkeypatch, send_error=error)


def test_rejected_recipient_is_a_definite_failure(monkeypatch):
    with pytest.raises(RuntimeError):
        send(monkeypatch, send_error=smtplib.SMTPRecipientsRefused({}))


def test_bad_login(monkeypatch):
    with pytest.raises(RuntimeError, match="App Password"):
        send(monkeypatch, login_error=smtplib.SMTPAuthenticationError(535, b"no"))
