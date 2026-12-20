"""Etsy price plugin."""

from __future__ import annotations

import re
from typing import Optional, Tuple

HOSTS = ["etsy.com"]


def _norm(raw: str):
    if raw is None:
        return None
    s = str(raw).replace(",", "").replace(" ", "")
    s = re.sub(r"[^\d.]", "", s)
    try:
        return float(s)
    except ValueError:
        return None


def parse(page: str, url: str = "") -> Optional[Tuple[float, str, str]]:
    for pat in (
        r'data-buy-box-region[^>]*>.*?\$([0-9]+(?:\.[0-9]{2})?)',
        r'"price"\s*:\s*\{\s*"amount"\s*:\s*([\d.]+)',
        r'content=["\']([\d.]+)["\'][^>]*itemprop=["\']price["\']',
        r'itemprop=["\']price["\'][^>]*content=["\']([\d.]+)["\']',
    ):
        m = re.search(pat, page, re.I | re.S)
        if not m:
            continue
        price = _norm(m.group(1))
        if price and price >= 1:
            return price, "USD", "etsy"
    return None
