"""Optional Playwright backend for pricewatch (enhanced branch).

Install:
    pip install playwright
    playwright install chromium

Enable:
    export PRICEWATCH_USE_PLAYWRIGHT=1
    # or: python3 pricewatch.py check --browser playwright

This module is imported only when requested. The core pricewatch.py stays
importable without Playwright installed.
"""

from __future__ import annotations

import re
from typing import Optional, Tuple

# Imported lazily inside functions so missing package does not break core.


def available() -> bool:
    try:
        import playwright  # noqa: F401
        return True
    except ImportError:
        return False


def _norm_number(raw: str):
    if raw is None:
        return None
    s = str(raw)
    s = s.replace("\u00a0", "").replace("\u202f", "").replace("\u2009", "").replace(" ", "")
    s = s.replace(",", ".")
    s = re.sub(r"[^\d.]", "", s)
    if not s or s.count(".") > 1:
        s = s.replace(".", "") if s.count(".") > 1 else s
    try:
        return float(s)
    except ValueError:
        return None


def _extract_from_text(text: str, title: str = ""):
    """Best-effort price extraction from visible text / title after browser render."""
    blob = (title or "") + "\n" + (text or "")

    patterns = [
        # Russian
        (r"купить\s+(?:по\s+цене\s+)?за\s+([\d\s\u00a0]{2,14}?)\s*(?:₽|руб)", "RUB"),
        (r"([\d\s\u00a0]{2,14}?)\s*(?:₽|руб\.?)", "RUB"),
        # USD / EUR / GBP
        (r"(?:US\s*)?\$\s*([\d,]+(?:\.\d{1,2})?)", "USD"),
        (r"([\d,]+(?:\.\d{1,2})?)\s*(?:USD|US\$)", "USD"),
        (r"€\s*([\d.,]+)", "EUR"),
        (r"([\d.,]+)\s*€", "EUR"),
        (r"£\s*([\d,]+(?:\.\d{1,2})?)", "GBP"),
    ]
    for pat, cur in patterns:
        m = re.search(pat, blob, re.I)
        if m:
            price = _norm_number(m.group(1))
            if price and price >= 0.5:
                return price, cur
    return None, None


def fetch_price(
    url: str,
    *,
    timeout_ms: int = 45000,
    headless: bool = True,
    proxy: Optional[str] = None,
) -> Tuple[Optional[float], Optional[str], str, Optional[str], Optional[str]]:
    """Open URL in Chromium via Playwright and try to read the price.

    Returns: (price, currency, source, error, page_title)
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None, None, "playwright", "playwright_not_installed", None

    proxy_cfg = None
    if proxy:
        # Accept full URL: http://user:pass@host:port
        proxy_cfg = {"server": proxy}

    title = None
    text = ""
    try:
        with sync_playwright() as p:
            launch_args = {"headless": headless}
            if proxy_cfg:
                launch_args["proxy"] = proxy_cfg
            browser = p.chromium.launch(**launch_args)
            context = browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/131.0.0.0 Safari/537.36"
                ),
                locale="ru-RU",
            )
            page = context.new_page()
            page.set_default_timeout(timeout_ms)
            try:
                page.goto(url, wait_until="domcontentloaded")
                # Give late JS a moment on heavy marketplaces
                page.wait_for_timeout(2500)
                title = page.title() or ""
                text = page.inner_text("body") or ""
            finally:
                context.close()
                browser.close()
    except Exception as exc:
        return None, None, "playwright", f"playwright: {exc}", title

    price, currency = _extract_from_text(text, title)
    if price:
        return price, currency or "RUB", "playwright", None, title

    # Fallback: try common price selectors (best-effort, sites change often)
    # We already closed the browser; extraction from text is the main path.
    return None, None, "playwright", "цену на странице не нашёл (playwright)", title
