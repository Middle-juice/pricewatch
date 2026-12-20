"""Amazon price plugin."""

from __future__ import annotations

import re
from typing import Optional, Tuple

HOSTS = ["amazon.com", "amazon.de", "amazon.co.uk", "amazon.ru"]


def _norm(raw: str):
    if raw is None:
        return None
    s = str(raw).replace("\u00a0", "").replace(" ", "").replace(",", "")
    s = re.sub(r"[^\d.]", "", s)
    try:
        return float(s)
    except ValueError:
        return None


def parse(page: str, url: str = "") -> Optional[Tuple[float, str, str]]:
    for pat in (
        r'id=["\']priceblock_ourprice["\'][^>]*>.*?([\d.,]+)',
        r'id=["\']priceblock_dealprice["\'][^>]*>.*?([\d.,]+)',
        r'class=["\'][^"\']*a-price-whole["\'][^>]*>([\d,]+)',
        r'"priceAmount"\s*:\s*([\d.]+)',
        r'itemprop=["\']price["\'][^>]*content=["\']([\d.]+)["\']',
    ):
        m = re.search(pat, page, re.I | re.S)
        if not m:
            continue
        price = _norm(m.group(1))
        if price and price >= 1:
            cur = "USD"
            if "amazon.de" in (url or "") or "amazon.ru" in (url or ""):
                cur = "EUR" if "amazon.de" in url else "RUB"
            elif "amazon.co.uk" in (url or ""):
                cur = "GBP"
            return price, cur, "amazon"
    return None
