"""eBay price plugin."""

from __future__ import annotations

import re
from typing import Optional, Tuple

HOSTS = ["ebay.com", "ebay.de", "ebay.co.uk", "ebay.fr"]


def _norm(raw: str):
    if raw is None:
        return None
    s = str(raw).replace("\u00a0", "").replace(" ", "")
    if re.search(r"\d+\.\d{3},\d{2}$", s):
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", ".")
    s = re.sub(r"[^\d.]", "", s)
    try:
        return float(s)
    except ValueError:
        return None


def parse(page: str, url: str = "") -> Optional[Tuple[float, str, str]]:
    for pat in (
        r'itemprop=["\']price["\'][^>]*content=["\']([\d.,]+)["\']',
        r'content=["\']([\d.,]+)["\'][^>]*itemprop=["\']price["\']',
        r'"price"\s*:\s*([\d.]+)',
        r'data-testid=["\']x-price-primary["\'][^>]*>.*?([\d.,]+)',
    ):
        m = re.search(pat, page, re.I | re.S)
        if not m:
            continue
        price = _norm(m.group(1))
        if not price or price < 1:
            continue
        snippet = page[max(0, m.start() - 100) : m.end() + 100]
        cur = "USD"
        if "EUR" in snippet or "€" in snippet:
            cur = "EUR"
        elif "GBP" in snippet or "£" in snippet:
            cur = "GBP"
        return price, cur, "ebay"
    return None
