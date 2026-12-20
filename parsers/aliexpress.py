"""AliExpress price plugin."""

from __future__ import annotations

import re
from typing import Optional, Tuple

HOSTS = ["aliexpress.ru", "aliexpress.com"]


def _norm(raw: str):
    if raw is None:
        return None
    s = str(raw).replace("\u00a0", "").replace(" ", "").replace(",", ".")
    s = re.sub(r"[^\d.]", "", s)
    if not s or s.count(".") > 1:
        s = s.replace(".", "") if s.count(".") > 1 else s
    try:
        return float(s)
    except ValueError:
        return None


def parse(page: str, url: str = "") -> Optional[Tuple[float, str, str]]:
    for pat in (
        r'"skuActivityAmount"\s*:\s*\{\s*"value"\s*:\s*([\d.]+)',
        r'"formatedActivityPrice"\s*:\s*"[^\d]*([\d.,]+)',
        r'"formatedPrice"\s*:\s*"[^\d]*([\d.,]+)',
        r'data-price=["\']([\d.,]+)["\']',
        r'itemprop=["\']price["\'][^>]*content=["\']([\d.,]+)["\']',
    ):
        m = re.search(pat, page, re.I)
        if not m:
            continue
        price = _norm(m.group(1))
        if not price or price < 0.5:
            continue
        cur = "USD"
        snippet = page[max(0, m.start() - 200) : m.end() + 200]
        if "₽" in snippet or "RUB" in snippet:
            cur = "RUB"
        elif "€" in snippet:
            cur = "EUR"
        return price, cur, "aliexpress"
    return None
