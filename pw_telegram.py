"""Telegram notifications for pricewatch (enhanced branch).

Stdlib only — Bot API via urllib.

Environment:

  PRICEWATCH_TELEGRAM_BOT_TOKEN=123456:ABC...
  PRICEWATCH_TELEGRAM_CHAT_ID=123456789          # or @channelusername
  PRICEWATCH_TELEGRAM_AUTO=1                     # notify after check without --telegram
  PRICEWATCH_TELEGRAM_ON_ERRORS=1                # also notify when only errors
  PRICEWATCH_TELEGRAM_TIMEOUT=15

CLI:

  python3 pricewatch.py check --chat --telegram
  python3 pricewatch.py check --json --telegram
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional


def configured() -> bool:
    return bool(
        os.environ.get("PRICEWATCH_TELEGRAM_BOT_TOKEN", "").strip()
        and os.environ.get("PRICEWATCH_TELEGRAM_CHAT_ID", "").strip()
    )


def auto_enabled() -> bool:
    return os.environ.get("PRICEWATCH_TELEGRAM_AUTO", "").strip().lower() in (
        "1",
        "true",
        "yes",
    )


def should_notify(alerts: List[dict], errors: List[dict]) -> bool:
    if alerts:
        return True
    if errors and os.environ.get("PRICEWATCH_TELEGRAM_ON_ERRORS", "").strip().lower() in (
        "1",
        "true",
        "yes",
    ):
        return True
    return False


def _fmt_price(value) -> str:
    if value is None:
        return "—"
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    if v.is_integer():
        return "{:,.0f}".format(v).replace(",", " ")
    return "{:,.2f}".format(v).replace(",", " ").replace(".", ",")


def format_message(alerts: List[dict], errors: List[dict]) -> str:
    """Human-readable Telegram text."""
    lines: List[str] = []
    for a in alerts:
        name = (a.get("name") or "товар")[:80]
        price = _fmt_price(a.get("price"))
        cur = a.get("currency") or ""
        reasons = a.get("reasons") or []
        head = "%s — %s %s" % (name, price, cur)
        if "drop" in reasons:
            delta = a.get("delta")
            pct = a.get("pct")
            head = "🔻 " + head
            if delta is not None and pct is not None:
                head += " (%+g, %+0.0f%%)" % (-float(delta), -float(pct))
            prev = a.get("prev")
            if prev is not None:
                head += "\nбыло %s" % _fmt_price(prev)
        elif "target" in reasons:
            head = "🎯 " + head + " — целевая цена"
        url = a.get("url") or ""
        if url:
            head += "\n" + url
        lines.append(head)

    if errors:
        bad = []
        for e in errors[:8]:
            bad.append(
                "%s (#%s): %s"
                % (
                    (e.get("name") or "?")[:40],
                    e.get("id", "?"),
                    (e.get("error") or "")[:80],
                )
            )
        lines.append("Не проверено:\n" + "\n".join(bad))

    if not lines:
        return "pricewatch: проверка без алертов"

    text = "\n\n".join(lines)
    if len(text) > 4000:
        text = text[:3990] + "…"
    return text


def send_message(text: str) -> Dict[str, Any]:
    token = os.environ.get("PRICEWATCH_TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("PRICEWATCH_TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        return {"ok": False, "error": "TELEGRAM_BOT_TOKEN or CHAT_ID not set"}

    try:
        timeout = float(os.environ.get("PRICEWATCH_TELEGRAM_TIMEOUT", "15") or "15")
    except ValueError:
        timeout = 15.0

    api = "https://api.telegram.org/bot%s/sendMessage" % token
    body = urllib.parse.urlencode(
        {
            "chat_id": chat_id,
            "text": text,
            "disable_web_page_preview": "1",
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        api,
        data=body,
        headers={
            "Content-Type": "application/x-www-form-urlencoded; charset=utf-8",
            "User-Agent": "pricewatch-telegram/1",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            data = json.loads(raw) if raw else {}
            ok = bool(data.get("ok"))
            return {
                "ok": ok,
                "status": getattr(resp, "status", None) or resp.getcode(),
                "api": data,
            }
    except urllib.error.HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", "replace")[:300]
        except Exception:
            pass
        return {"ok": False, "status": int(exc.code), "error": err_body or str(exc)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}


def maybe_notify(
    *,
    alerts: List[dict],
    errors: List[dict],
    force: bool = False,
) -> Optional[Dict[str, Any]]:
    if not configured():
        return None
    if not force and not auto_enabled():
        return None
    if not should_notify(alerts, errors) and not force:
        return None
    text = format_message(alerts, errors)
    return send_message(text)
