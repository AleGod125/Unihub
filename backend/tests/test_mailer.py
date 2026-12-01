"""Credentials e-mail: content, delivery states, and what the endpoints report."""
from __future__ import annotations

import smtplib

from app.services import mailer
from tests.test_admissions import as_admisiones, form, post

CREDS = dict(name="Laura Sofía Prueba", role="estudiante", university="Universidad <Test>", institutional_email="lprueba1@up.edu.co",
             activation_code="AB12-CD34")


def test_template_carries_the_credentials_and_escapes_markup(app):
    with app.app_context():
        subject, text, html = mailer.render_credentials(
            name=CREDS["name"], role="estudiante", university=CREDS["university"], institutional_email=CREDS["institutional_email"],
            activation_code=CREDS["activation_code"], expires_days=30, login_url="https://unihub.test/acceso")
    assert "Laura" in subject
    for part in (text, html):
        assert "lprueba1@up.edu.co" in part and "AB12-CD34" in part
    assert "<Test>" not in html and "&lt;Test&gt;" in html
    assert 'href="https://unihub.test/acceso"' in html


def test_states_without_smtp_or_address(app):
    with app.app_context():
        app.config.update(SMTP_HOST="", SMTP_USER="", SMTP_PASSWORD="")
        assert mailer.send_credentials(to="a@example.com", **CREDS)["status"] == "not_configured"
        assert mailer.send_credentials(to=None, **CREDS)["status"] == "no_address"
        assert mailer.send_credentials(to="no-es-un-correo", **CREDS)["status"] == "no_address"


def test_sends_over_smtp_and_reports_failure(app, monkeypatch):
    sent = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=None): sent.append(("connect", host, port))
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self, context=None): sent.append("tls")
        def login(self, user, password): sent.append(("login", user))
        def send_message(self, message, from_addr=None): sent.append(("msg", message["To"], from_addr, message["Subject"]))

    app.config.update(SMTP_HOST="smtp.test", SMTP_PORT=587, SMTP_USER="uni@test.co", SMTP_PASSWORD="secret", SMTP_FROM="", SMTP_SECURITY="starttls")
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    with app.app_context():
        result = mailer.send_credentials(to="  persona@example.com ", **CREDS)
    assert result == {"status": "sent", "to": "persona@example.com"}
    assert ("login", "uni@test.co") in sent and "tls" in sent
    assert any(isinstance(s, tuple) and s[0] == "msg" and s[1] == "persona@example.com" and s[2] == "uni@test.co" for s in sent)

    def boom(*a, **k): raise smtplib.SMTPAuthenticationError(535, b"bad credentials")
    monkeypatch.setattr(smtplib, "SMTP", boom)
    with app.app_context():
        assert mailer.send_credentials(to="persona@example.com", **CREDS)["status"] == "failed"
    app.config.update(SMTP_HOST="", SMTP_USER="", SMTP_PASSWORD="")


def test_test_redirect_sends_elsewhere_but_still_reports_the_typed_address(app, monkeypatch):
    sent = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=None): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self, context=None): pass
        def login(self, user, password): pass
        def send_message(self, message, from_addr=None): sent.append((message["To"], message["Subject"]))

    app.config.update(SMTP_HOST="smtp.test", SMTP_PORT=587, SMTP_USER="uni@test.co", SMTP_PASSWORD="secret",
                      SMTP_FROM="", SMTP_SECURITY="starttls", MAIL_TEST_REDIRECT_TO="qa@test.co")
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    with app.app_context():
        result = mailer.send_credentials(to="laura@example.com", **CREDS)
    # The caller/UI still sees the address that was typed in, not the test inbox it actually went to.
    assert result == {"status": "sent", "to": "laura@example.com"}
    assert sent[0][0] == "qa@test.co"
    assert "laura@example.com" in sent[0][1]  # the subject says who it was really for
    app.config.update(SMTP_HOST="", SMTP_USER="", SMTP_PASSWORD="", MAIL_TEST_REDIRECT_TO="")


def test_admission_reports_the_mail_status(client, world, app):
    app.config.update(SMTP_HOST="", SMTP_USER="", SMTP_PASSWORD="")
    token = as_admisiones(client, world)
    body = post(client, token, form(world.p1, "1002003555")).get_json()
    assert body["email"] == {"status": "not_configured", "to": "laura@example.com"}
    assert body["activationCode"]


def test_dev_account_switch_can_be_turned_off(client, world, app):
    app.debug = True
    app.config["DEV_ACCOUNT_SWITCH"] = True
    assert client.get("/api/v1/auth/dev-accounts").status_code == 200
    app.config["DEV_ACCOUNT_SWITCH"] = False
    assert client.get("/api/v1/auth/dev-accounts").status_code == 404
    assert client.post("/api/v1/auth/dev-switch", json={"email": "x@y.co"}).status_code in (404, 403)
    app.debug = False
