"""Credentials e-mail: sent over SMTP when a student or professor account is created.

Sending is synchronous (short timeout) so the caller can tell the user the truth:
`sent`, `failed` (the account exists, hand the credentials over manually),
`not_configured` (no SMTP settings) or `no_address` (nobody to send it to).
Nothing here ever logs the SMTP password.
"""
from __future__ import annotations

import logging
import re
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, parseaddr
from html import escape

from flask import current_app

log = logging.getLogger(__name__)
_ADDRESS = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
ROLE_LABELS = {"estudiante": "estudiante", "profesor": "profesor", "decano": "decano", "director": "director de programa"}


def is_configured() -> bool:
    cfg = current_app.config
    return bool(cfg.get("SMTP_HOST") and cfg.get("SMTP_USER") and cfg.get("SMTP_PASSWORD"))


def is_address(value: str | None) -> bool:
    return bool(value and _ADDRESS.match(value.strip()))


def render_credentials(*, name: str, role: str, university: str, institutional_email: str, activation_code: str,
                       expires_days: int, login_url: str) -> tuple[str, str, str]:
    """(subject, plain text, html). HTML uses tables and inline styles so mail clients render it alike."""
    role_label = ROLE_LABELS.get(role, role)
    first = name.split()[0] if name.split() else name
    subject = f"Tu cuenta de UniHub está lista, {first}"
    text = (
        f"Hola {first},\n\n"
        f"Te damos la bienvenida a UniHub de {university}. Tu cuenta de {role_label} ya está creada.\n\n"
        f"Correo institucional: {institutional_email}\n"
        f"Código de activación: {activation_code}\n\n"
        f"El código sirve una sola vez y vence en {expires_days} días.\n\n"
        f"Cómo activarla:\n1. Entra a {login_url}\n2. Escribe tu correo institucional.\n"
        f"3. Ingresa el código de activación y crea tu contraseña.\n\n"
        "UniHub nunca te pedirá tu contraseña por correo. Si no esperabas este mensaje, ignóralo.\n"
    )
    e = {k: escape(str(v)) for k, v in dict(first=first, role=role_label, uni=university, mail=institutional_email,
                                              code=activation_code, days=expires_days, url=login_url).items()}
    font = "font-family:Inter,'Segoe UI',Helvetica,Arial,sans-serif"
    html = f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light"><title>{escape(subject)}</title></head>
<body style="margin:0;padding:0;background:#eef1f7;{font};-webkit-text-size-adjust:100%">
<div style="display:none;max-height:0;overflow:hidden;opacity:0">Tus credenciales de primer ingreso a UniHub: correo institucional y código de activación.</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#eef1f7"><tr><td align="center" style="padding:32px 12px">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="width:100%;max-width:600px">
<tr><td style="background:#2f55d4;height:4px;line-height:4px;font-size:0;border-radius:14px 14px 0 0">&nbsp;</td></tr>
<tr><td style="background:#0b0f17;padding:26px 32px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>
<td style="{font};font-size:22px;font-weight:700;color:#ffffff;letter-spacing:-0.3px">UniHub<span style="color:#8ea1ff">&nbsp;&bull;</span></td>
<td align="right" style="{font};font-size:12px;color:#94a0b8">{e['uni']}</td>
</tr></table></td></tr>
<tr><td style="background:#ffffff;padding:36px 32px 8px">
<p style="margin:0 0 6px;{font};font-size:13px;font-weight:600;color:#2f55d4;text-transform:uppercase;letter-spacing:1px">Cuenta creada</p>
<h1 style="margin:0 0 14px;{font};font-size:28px;line-height:1.2;color:#0e1117;font-weight:700">Te damos la bienvenida, {e['first']}</h1>
<p style="margin:0 0 24px;{font};font-size:16px;line-height:1.6;color:#363c47">Tu cuenta de <strong style="color:#0e1117">{e['role']}</strong> en {e['uni']} ya está lista. Estas son tus credenciales de primer ingreso; guárdalas en un lugar seguro.</p>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f3f6fd;border:1px solid #dbe3f5;border-radius:14px"><tr><td style="padding:22px 24px">
<p style="margin:0 0 4px;{font};font-size:12px;font-weight:600;color:#596070;text-transform:uppercase;letter-spacing:.8px">Tu correo institucional</p>
<p style="margin:0 0 20px;{font};font-size:18px;font-weight:700;color:#0e1117;word-break:break-all">{e['mail']}</p>
<p style="margin:0 0 8px;{font};font-size:12px;font-weight:600;color:#596070;text-transform:uppercase;letter-spacing:.8px">Código de activación</p>
<table role="presentation" cellpadding="0" cellspacing="0"><tr><td style="background:#ffffff;border:2px dashed #2f55d4;border-radius:10px;padding:12px 22px;font-family:'SFMono-Regular',Menlo,Consolas,monospace;font-size:28px;font-weight:700;letter-spacing:5px;color:#0b0f17">{e['code']}</td></tr></table>
<p style="margin:12px 0 0;{font};font-size:13px;color:#596070">Sirve una sola vez y vence en {e['days']} días.</p>
</td></tr></table>
<table role="presentation" cellpadding="0" cellspacing="0" style="margin:28px 0 8px"><tr><td style="background:#2f55d4;border-radius:10px">
<a href="{e['url']}" style="display:inline-block;padding:15px 32px;{font};font-size:16px;font-weight:700;color:#ffffff;text-decoration:none">Activar mi cuenta</a>
</td></tr></table>
</td></tr>
<tr><td style="background:#ffffff;padding:20px 32px 32px">
<p style="margin:0 0 12px;{font};font-size:15px;font-weight:700;color:#0e1117">Cómo activarla</p>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="{font};font-size:15px;line-height:1.5;color:#363c47">
<tr><td width="30" valign="top" style="padding:0 0 10px"><span style="display:inline-block;width:22px;height:22px;line-height:22px;text-align:center;border-radius:11px;background:#e6ebfb;color:#2f55d4;font-size:12px;font-weight:700">1</span></td><td style="padding:0 0 10px">Entra a <a href="{e['url']}" style="color:#2f55d4;font-weight:600">{e['url']}</a></td></tr>
<tr><td width="30" valign="top" style="padding:0 0 10px"><span style="display:inline-block;width:22px;height:22px;line-height:22px;text-align:center;border-radius:11px;background:#e6ebfb;color:#2f55d4;font-size:12px;font-weight:700">2</span></td><td style="padding:0 0 10px">Escribe tu correo institucional.</td></tr>
<tr><td width="30" valign="top"><span style="display:inline-block;width:22px;height:22px;line-height:22px;text-align:center;border-radius:11px;background:#e6ebfb;color:#2f55d4;font-size:12px;font-weight:700">3</span></td><td>Ingresa el código de activación y crea tu contraseña.</td></tr>
</table></td></tr>
<tr><td style="background:#f7f8fb;border-top:1px solid #e3e7f0;border-radius:0 0 14px 14px;padding:20px 32px">
<p style="margin:0 0 6px;{font};font-size:12px;line-height:1.6;color:#596070">UniHub nunca te pedirá tu contraseña por correo. Si no esperabas este mensaje, puedes ignorarlo.</p>
<p style="margin:0;{font};font-size:12px;color:#8a93a6">UniHub &middot; {e['uni']}</p>
</td></tr>
</table></td></tr></table></body></html>"""
    return subject, text, html


def send_credentials(*, to: str | None, name: str, role: str, university: str, institutional_email: str,
                     activation_code: str) -> dict:
    """Sends the credentials; never raises. Returns {"status": ..., "to": ...} (the address the
    recipient entered — the caller and the UI never learn about a test redirect)."""
    if not is_address(to):
        return {"status": "no_address", "to": None}
    to = to.strip()
    if not is_configured():
        return {"status": "not_configured", "to": to}
    cfg = current_app.config
    subject, text, html = render_credentials(
        name=name, role=role, university=university, institutional_email=institutional_email, activation_code=activation_code,
        expires_days=cfg["ACTIVATION_CODE_TTL_DAYS"], login_url=f"{cfg['APP_PUBLIC_URL'].rstrip('/')}/acceso",
    )
    redirect = cfg.get("MAIL_TEST_REDIRECT_TO") or ""
    send_to = redirect if redirect else to
    if redirect:
        subject = f"[Prueba, para {to}] {subject}"
        note = f"Destinatario real: {to} (redirigido a este correo de pruebas)\n\n"
        text = note + text
        html = html.replace(
            "<div style=\"display:none;max-height:0;overflow:hidden;opacity:0\">",
            f"<div style=\"display:none;max-height:0;overflow:hidden;opacity:0\">Destinatario real: {escape(to)}. ",
            1,
        )
    sender = cfg.get("SMTP_FROM") or cfg["SMTP_USER"]
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender if "<" in sender else formataddr(("UniHub", sender))
    message["To"] = send_to
    message.set_content(text)
    message.add_alternative(html, subtype="html")
    try:
        if cfg["SMTP_SECURITY"] == "ssl":
            client = smtplib.SMTP_SSL(cfg["SMTP_HOST"], cfg["SMTP_PORT"], timeout=10, context=ssl.create_default_context())
        else:
            client = smtplib.SMTP(cfg["SMTP_HOST"], cfg["SMTP_PORT"], timeout=10)
        with client:
            if cfg["SMTP_SECURITY"] != "ssl":
                client.starttls(context=ssl.create_default_context())
            client.login(cfg["SMTP_USER"], cfg["SMTP_PASSWORD"])
            client.send_message(message, from_addr=parseaddr(message["From"])[1])
    except (smtplib.SMTPException, OSError) as err:
        log.warning("Credentials e-mail to %s failed: %s", to, type(err).__name__)
        return {"status": "failed", "to": to}
    return {"status": "sent", "to": to}
