"""Generic visible-price fallback (price_color, product-price, item-price, etc.).

Catches demo shops and simple storefronts where price is only in a CSS class,
not in JSON-LD / microdata / meta.
"""

from __future__ import annotations

import re
from typing import Optional, Tuple

HOSTS = [
    "books.toscrape.com",
    "toscrape.com",
    "webscraper.io",
]


def _norm(raw: str):
    if raw is None:
        return None
    s = str(raw).replace("\u00a0", " ").strip()
    cur = None
    if "£" in s or "GBP" in s.upper():
        cur = "GBP"
    elif "$" in s or "USD" in s.upper():
        cur = "USD"
    elif "€" in s or "EUR" in s.upper():
        cur = "EUR"
    elif "₽" in s or "руб" in s.lower():
        cur = "RUB"
    s = s.replace(",", ".") if s.count(",") == 1 and s.count(".") == 0 else s
    s = re.sub(r"[^\d.]", "", s.replace(" ", ""))
    if not s or s.count(".") > 1:
        return None, cur
    try:
        return float(s), cur
    except ValueError:
        return None, cur


def parse(page: str, url: str = "") -> Optional[Tuple[float, str, str]]:
    patterns = (
        r'class=["\'][^"\']*price_color[^"\']*["\'][^>]*>([^<]+)',
        r'class=["\'][^"\']*product-price[^"\']*["\'][^>]*>([^<]+)',
        r'class=["\'][^"\']*price[^"\']*["\'][^>]*>\s*([£$€₽]\s*[\d\s.,]+)',
        r'itemprop=["\']price["\'][^>]*>\s*([£$€₽]?[\d\s.,]+)',
        r'<p[^>]*class=["\'][^"\']*price[^"\']*["\'][^>]*>\s*([£$€₽][\d\s.,]+)',
    )
    for pat in patterns:
        m = re.search(pat, page, re.I)
        if not m:
            continue
        price, cur = _norm(m.group(1))
        if price and price > 0:
            return price, cur or "USD", "generic_price"
    return None
