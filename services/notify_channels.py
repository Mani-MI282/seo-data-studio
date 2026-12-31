"""Telegram + HTML email notifications for SEO Data Studio."""
from __future__ import annotations

import html
import json
import os
import re
import smtplib
import ssl
import urllib.parse
import urllib.request
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Any, Optional

from services.paths import DATA_DIR

SETTINGS_PATH = DATA_DIR / "notify_settings.json"


def load_settings() -> dict[str, Any]:
    defaults = {
        "telegram_bot_token": os.environ.get("TELEGRAM_BOT_TOKEN", ""),
        "telegram_chat_id": os.environ.get("TELEGRAM_CHAT_ID", ""),
        "smtp_host": os.environ.get("SMTP_HOST", ""),
        "smtp_port": int(os.environ.get("SMTP_PORT", "587") or 587),
        "smtp_user": os.environ.get("SMTP_USER", ""),
        "smtp_password": os.environ.get("SMTP_PASSWORD", ""),
        "smtp_from": os.environ.get("SMTP_FROM", ""),
        "smtp_to": os.environ.get("SMTP_TO", ""),
        "smtp_use_tls": True,
        "enable_telegram": False,
        "enable_email": True,
    }
    if SETTINGS_PATH.exists():
        try:
            data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            defaults.update({k: v for k, v in data.items() if v is not None})
        except Exception:
            pass
    return defaults


_SECRET_KEYS = ("smtp_password", "telegram_bot_token")


def save_settings(data: dict[str, Any]) -> None:
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    cur = load_settings()
    incoming = dict(data)
    # A blank secret means "keep the stored value", not "erase it".
    for key in _SECRET_KEYS:
        if key in incoming and not str(incoming[key] or "").strip():
            incoming.pop(key)
    cur.update(incoming)
    # Secrets are stored in plain JSON (documented limitation); restrict the file to the owner.
    tmp = SETTINGS_PATH.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(cur, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, SETTINGS_PATH)


def _redact_token(text: str, token: str) -> str:
    """Remove the Telegram bot token from error text (it is part of the request URL)."""
    if token:
        text = text.replace(token, "***")
    return re.sub(r"bot\d+:[A-Za-z0-9_-]+", "bot***", text)


def send_telegram(text: str, settings: Optional[dict] = None) -> dict[str, Any]:
    s = settings or load_settings()
    token = (s.get("telegram_bot_token") or "").strip()
    chat_id = str(s.get("telegram_chat_id") or "").strip()
    if not s.get("enable_telegram", True):
        return {"ok": False, "skipped": True, "reason": "telegram disabled"}
    if not token or not chat_id:
        return {"ok": False, "skipped": True, "reason": "token/chat_id missing"}
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    body = urllib.parse.urlencode(
        {"chat_id": chat_id, "text": text[:4000], "disable_web_page_preview": "1"}
    ).encode()
    req = urllib.request.Request(url, data=body, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        return {"ok": bool(raw.get("ok")), "raw": raw}
    except Exception as e:
        return {"ok": False, "error": _redact_token(str(e), token)}


def _html_email(title: str, intro: str, rows: list[tuple[str, str]], footer: str = "") -> str:
    # Every value may come from crawled pages (titles, URLs), so escape all of it.
    title, intro = html.escape(str(title)), html.escape(str(intro))
    items = "".join(
        f"""
        <tr>
          <td style="padding:10px 14px;border-bottom:1px solid #E9E4F5;color:#6B7280;font-size:13px;">{html.escape(str(k))}</td>
          <td style="padding:10px 14px;border-bottom:1px solid #E9E4F5;color:#111827;font-size:13px;font-weight:600;">{html.escape(str(v))}</td>
        </tr>"""
        for k, v in rows
    )
    return f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head><meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/></head>
<body style="margin:0;padding:0;background:#0B0B12;font-family:Tahoma,Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#0B0B12;padding:28px 12px;">
    <tr><td align="center">
      <table width="560" cellpadding="0" cellspacing="0" style="background:linear-gradient(180deg,#161224,#0E0E16);border:1px solid rgba(167,139,250,.28);border-radius:18px;overflow:hidden;">
        <tr>
          <td style="padding:22px 24px;background:linear-gradient(135deg,#6D28D9,#8B5CF6);">
            <div style="color:#fff;font-size:11px;opacity:.85;letter-spacing:.04em;">SEO DATA STUDIO</div>
            <div style="color:#fff;font-size:20px;font-weight:700;margin-top:6px;">{title}</div>
          </td>
        </tr>
        <tr>
          <td style="padding:20px 24px 8px 24px;color:#E5E7EB;font-size:14px;line-height:1.7;">{intro}</td>
        </tr>
        <tr>
          <td style="padding:8px 16px 20px 16px;">
            <table width="100%" cellpadding="0" cellspacing="0" style="background:rgba(255,255,255,.04);border-radius:12px;border:1px solid rgba(167,139,250,.18);">
              {items}
            </table>
          </td>
        </tr>
        <tr>
          <td style="padding:0 24px 22px 24px;color:#9CA3AF;font-size:12px;line-height:1.6;">{html.escape(footer) if footer else "این پیام خودکار از SEO Data Studio ارسال شده است."}</td>
        </tr>
      </table>
    </td></tr>
  </table>
</body>
</html>"""


def send_email(
    subject: str,
    title: str,
    intro: str,
    rows: list[tuple[str, str]],
    attachments: Optional[list[Path]] = None,
    settings: Optional[dict] = None,
) -> dict[str, Any]:
    s = settings or load_settings()
    if not s.get("enable_email", True):
        return {"ok": False, "skipped": True, "reason": "email disabled"}
    host = (s.get("smtp_host") or "").strip()
    user = (s.get("smtp_user") or "").strip()
    password = (s.get("smtp_password") or "").strip()
    from_addr = (s.get("smtp_from") or user or "").strip()
    to_addr = (s.get("smtp_to") or "").strip()
    port = int(s.get("smtp_port") or 587)
    if not host or not to_addr or not from_addr:
        return {"ok": False, "skipped": True, "reason": "smtp settings incomplete"}

    html = _html_email(title, intro, rows)
    msg = MIMEMultipart("mixed")
    msg["Subject"] = subject
    msg["From"] = from_addr
    msg["To"] = to_addr
    alt = MIMEMultipart("alternative")
    alt.attach(MIMEText(intro + "\n" + "\n".join(f"{k}: {v}" for k, v in rows), "plain", "utf-8"))
    alt.attach(MIMEText(html, "html", "utf-8"))
    msg.attach(alt)

    for path in attachments or []:
        if path and Path(path).exists():
            part = MIMEApplication(Path(path).read_bytes(), Name=Path(path).name)
            part["Content-Disposition"] = f'attachment; filename="{Path(path).name}"'
            msg.attach(part)

    try:
        if s.get("smtp_use_tls", True):
            context = ssl.create_default_context()
            with smtplib.SMTP(host, port, timeout=40) as server:
                server.ehlo()
                server.starttls(context=context)
                server.ehlo()
                if user and password:
                    server.login(user, password)
                server.sendmail(from_addr, [to_addr], msg.as_string())
        else:
            with smtplib.SMTP(host, port, timeout=40) as server:
                if user and password:
                    server.login(user, password)
                server.sendmail(from_addr, [to_addr], msg.as_string())
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}
