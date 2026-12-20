"""Optional outbound webhooks for pricewatch (enhanced branch).

Stdlib only. POST JSON to PRICEWATCH_WEBHOOK_URL.

Environment:

  PRICEWATCH_WEBHOOK_URL=https://example.com/hook   # required to send
  PRICEWATCH_WEBHOOK_TOKEN=...                      # optional Bearer / X-Token
  PRICEWATCH_WEBHOOK_AUTO=1                         # send after check without --webhook
  PRICEWATCH_WEBHOOK_ON_ERRORS=1                    # also notify when only errors (no alerts)
  PRICEWATCH_WEBHOOK_TIMEOUT=15                     # seconds

CLI:

  python3 pricewatch.py check --json --webhook
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional


def configured() -> bool:
    return bool(os.environ.get("PRICEWATCH_WEBHOOK_URL", "").strip())


def auto_enabled() -> bool:
    return os.environ.get("PRICEWATCH_WEBHOOK_AUTO", "").strip().lower() in (
        "1",
        "true",
        "yes",
    )


def should_notify(alerts: List[dict], errors: List[dict]) -> bool:
    if alerts:
        return True
    if errors and os.environ.get("PRICEWATCH_WEBHOOK_ON_ERRORS", "").strip().lower() in (
        "1",
        "true",
        "yes",
    ):
        return True
    return False


def build_payload(
    *,
    alerts: List[dict],
    errors: List[dict],
    checked: int = 0,
    skipped: Optional[List[dict]] = None,
) -> Dict[str, Any]:
    import datetime as dt

    return {
        "event": "pricewatch.check",
        "checked_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "checked": checked,
        "alerts": alerts,
        "errors": errors,
        "skipped": skipped or [],
        "alert_count": len(alerts),
        "error_count": len(errors),
    }


def send(payload: Dict[str, Any]) -> Dict[str, Any]:
    """POST payload. Returns {ok, status, error}."""
    url = os.environ.get("PRICEWATCH_WEBHOOK_URL", "").strip()
    if not url:
        return {"ok": False, "error": "PRICEWATCH_WEBHOOK_URL not set"}

    try:
        timeout = float(os.environ.get("PRICEWATCH_WEBHOOK_TIMEOUT", "15") or "15")
    except ValueError:
        timeout = 15.0

    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "User-Agent": "pricewatch-webhook/1",
    }
    token = os.environ.get("PRICEWATCH_WEBHOOK_TOKEN", "").strip()
    if token:
        headers["Authorization"] = "Bearer %s" % token
        headers["X-Webhook-Token"] = token

    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", None) or resp.getcode()
            return {"ok": 200 <= int(status) < 300, "status": int(status)}
    except urllib.error.HTTPError as exc:
        return {"ok": False, "status": int(exc.code), "error": str(exc)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}


def maybe_notify(
    *,
    alerts: List[dict],
    errors: List[dict],
    checked: int = 0,
    skipped: Optional[List[dict]] = None,
    force: bool = False,
) -> Optional[Dict[str, Any]]:
    """Send webhook if configured and (force or auto) and should_notify.

    force=True corresponds to CLI --webhook.
    """
    if not configured():
        return None
    if not force and not auto_enabled():
        return None
    if not should_notify(alerts, errors) and not force:
        return None
    payload = build_payload(
        alerts=alerts, errors=errors, checked=checked, skipped=skipped
    )
    return send(payload)
