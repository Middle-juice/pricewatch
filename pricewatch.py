#!/usr/bin/env python3
"""pricewatch — track product prices from marketplaces and online stores.

Enhanced branch: optional Playwright + proxy rotation (see docs/ENHANCED.md).
Core path remains usable without optional packages.

Typical usage:
    python3 pricewatch.py add <url> [--target 4990]
    python3 pricewatch.py check --json
    python3 pricewatch.py check --browser playwright

Proxies: PRICEWATCH_PROXIES / PRICEWATCH_PROXY_FILE / HTTPS_PROXY
Retries: PRICEWATCH_RETRIES, PRICEWATCH_RETRY_DELAY, PRICEWATCH_RETRY_BACKOFF
Delay:   PRICEWATCH_DELAY (seconds between products)
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import html as htmllib
import json
import os
import re
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("PRICEWATCH_DB", os.path.join(BASE_DIR, "data", "prices.db"))
BROWSER_BIN = os.environ.get("PRICEWATCH_BROWSER", "genteam-browser")
USE_PLAYWRIGHT = os.environ.get("PRICEWATCH_USE_PLAYWRIGHT", "").strip() in ("1", "true", "yes")

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

MARKETPLACES = {
    "wildberries.ru": "Wildberries",
    "wb.ru": "Wildberries",
    "ozon.ru": "Ozon",
    "market.yandex.ru": "Яндекс Маркет",
    "aliexpress.ru": "AliExpress",
    "aliexpress.com": "AliExpress",
    "etsy.com": "Etsy",
    "ebay.com": "eBay",
    "ebay.de": "eBay",
    "ebay.co.uk": "eBay",
    "ebay.fr": "eBay",
    "amazon.com": "Amazon",
    "amazon.ru": "Amazon",
    "amazon.de": "Amazon",
    "amazon.co.uk": "Amazon",
    "avito.ru": "Avito",
    "megamarket.ru": "Мегамаркет",
    "lamoda.ru": "Lamoda",
    "dns-shop.ru": "DNS",
    "mvideo.ru": "М.Видео",
    "citilink.ru": "Ситилинк",
    "sbermegamarket.ru": "Мегамаркет",
}

UNSUPPORTED = {
    m.strip()
    for m in os.environ.get("PRICEWATCH_UNSUPPORTED", "Ozon,Яндекс Маркет").split(",")
    if m.strip()
}

CUR_SIGNS = {"₽": "RUB", "руб": "RUB", "р.": "RUB", "$": "USD", "€": "EUR", "₸": "KZT", "₴": "UAH", "¥": "CNY"}


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def connect() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS products (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            url           TEXT NOT NULL UNIQUE,
            name          TEXT NOT NULL,
            marketplace   TEXT,
            target_price  REAL,
            active        INTEGER NOT NULL DEFAULT 1,
            created_at    TEXT NOT NULL,
            last_price    REAL,
            last_currency TEXT,
            last_checked  TEXT,
            last_status   TEXT,
            last_source   TEXT,
            last_error    TEXT
        );
        CREATE TABLE IF NOT EXISTS prices (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
            price      REAL NOT NULL,
            currency   TEXT NOT NULL DEFAULT 'RUB',
            source     TEXT,
            checked_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_prices_pid ON prices(product_id, checked_at);
        CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
        """
    )
    return conn


def get_product(conn, pid: int):
    return conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()


def norm_number(raw: str):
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


def currency_of(text: str) -> str:
    for sign, code in CUR_SIGNS.items():
        if sign in text:
            return code
    return "RUB"


def parse_json_ld(page: str):
    for m in re.finditer(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', page, re.S | re.I
    ):
        blob = htmllib.unescape(m.group(1).strip())
        try:
            data = json.loads(blob)
        except Exception:
            continue
        stack = [data]
        while stack:
            node = stack.pop()
            if isinstance(node, list):
                stack.extend(node)
                continue
            if not isinstance(node, dict):
                continue
            if "@graph" in node:
                stack.append(node["@graph"])
            offers = node.get("offers")
            if isinstance(offers, list) and offers:
                stack.extend(offers)
            elif isinstance(offers, dict):
                stack.append(offers)
            raw_price = node.get("price")
            if raw_price is None:
                raw_price = node.get("lowPrice")
            if raw_price is not None and (
                node.get("@type") in ("Offer", "AggregateOffer") or "priceCurrency" in node
            ):
                price = norm_number(raw_price)
                if price and price >= 10:
                    return price, (node.get("priceCurrency") or "RUB").upper(), "json-ld"
    return None


def parse_microdata(page: str):
    m = re.search(
        r'itemprop=["\']price["\'][^>]*content=["\']([\d\s.,\u00a0]+)["\']', page, re.I
    ) or re.search(
        r'content=["\']([\d\s.,\u00a0]+)["\'][^>]*itemprop=["\']price["\']', page, re.I
    )
    if m:
        price = norm_number(m.group(1))
        if price and price >= 10:
            return price, currency_of(page[max(0, m.start() - 400):m.end() + 400]), "microdata"
    return None


def parse_meta(page: str):
    for prop in (
        "product:price:amount",
        "og:price:amount",
        "product:sale_price:amount",
        "twitter:data1",
    ):
        m = re.search(
            r'<meta[^>]+(?:property|name)=["\']%s["\'][^>]*content=["\']([^"\']+)["\']' % re.escape(prop),
            page,
            re.I,
        )
        if m:
            price = norm_number(m.group(1))
            if price and price >= 10:
                cur = re.search(
                    r'<meta[^>]+(?:property|name)=["\'](?:product|og):price:currency["\'][^>]*content=["\']([A-Z]{3})["\']',
                    page,
                    re.I,
                )
                return price, (cur.group(1).upper() if cur else "RUB"), "meta"
    return None


def parse_title(page: str):
    m = re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I)
    if not m:
        return None
    title = htmllib.unescape(re.sub(r"\s+", " ", m.group(1)))
    for pat in (
        r"купить\s+(?:по\s+цене\s+)?за\s+([\d\s\u00a0]{2,12}?)\s*(?:₽|руб)",
        r"цена\s*[:\-—]?\s*([\d\s\u00a0]{2,12}?)\s*(?:₽|руб)",
        r"[\-—]\s*([\d\s\u00a0]{2,12}?)\s*(?:₽|руб)\.?\s*$",
    ):
        mm = re.search(pat, title, re.I)
        if mm:
            price = norm_number(mm.group(1))
            if price and price >= 1:
                return price, "RUB", "title"
    for pat, cur in (
        (r"(?:US\s*)?\$\s*([\d,]+(?:\.\d{1,2})?)", "USD"),
        (r"([\d,]+(?:\.\d{1,2})?)\s*(?:USD|US\$)", "USD"),
        (r"€\s*([\d.,]+)", "EUR"),
        (r"([\d.,]+)\s*€", "EUR"),
        (r"£\s*([\d,]+(?:\.\d{1,2})?)", "GBP"),
        (r"([\d,]+(?:\.\d{1,2})?)\s*(?:GBP|£)", "GBP"),
        (r"¥\s*([\d,]+)", "CNY"),
        (r"([\d\s\u00a0]{2,12}?)\s*(?:₽|руб\.?)", "RUB"),
    ):
        mm = re.search(pat, title, re.I)
        if mm:
            price = norm_number(mm.group(1))
            if price and price >= 1:
                return price, cur, "title"
    return None


def parse_domain_specific(page: str, url: str = ""):
    host = urllib.parse.urlparse(url).netloc.lower() if url else ""
    if host.startswith("www."):
        host = host[4:]
    if "aliexpress." in host:
        for pat in (
            r'"skuActivityAmount"\s*:\s*\{\s*"value"\s*:\s*([\d.]+)',
            r'"formatedActivityPrice"\s*:\s*"[^\d]*([\d.,]+)',
            r'"formatedPrice"\s*:\s*"[^\d]*([\d.,]+)',
            r'data-price=["\']([\d.,]+)["\']',
            r'itemprop=["\']price["\'][^>]*content=["\']([\d.,]+)["\']',
        ):
            m = re.search(pat, page, re.I)
            if m:
                price = norm_number(m.group(1))
                if price and price >= 0.5:
                    cur = "USD"
                    snippet = page[max(0, m.start() - 200):m.end() + 200]
                    if "₽" in snippet or "RUB" in snippet:
                        cur = "RUB"
                    elif "€" in snippet:
                        cur = "EUR"
                    return price, cur, "aliexpress"
    if "etsy." in host:
        for pat in (
            r'data-buy-box-region[^>]*>.*?\$([0-9]+(?:\.[0-9]{2})?)',
            r'"price"\s*:\s*\{\s*"amount"\s*:\s*([\d.]+)',
            r'content=["\']([\d.]+)["\'][^>]*itemprop=["\']price["\']',
            r'itemprop=["\']price["\'][^>]*content=["\']([\d.]+)["\']',
        ):
            m = re.search(pat, page, re.I | re.S)
            if m:
                price = norm_number(m.group(1))
                if price and price >= 1:
                    return price, "USD", "etsy"
    if "ebay." in host:
        for pat in (
            r'itemprop=["\']price["\'][^>]*content=["\']([\d.,]+)["\']',
            r'content=["\']([\d.,]+)["\'][^>]*itemprop=["\']price["\']',
            r'"price"\s*:\s*([\d.]+)',
            r'data-testid=["\']x-price-primary["\'][^>]*>.*?([\d.,]+)',
        ):
            m = re.search(pat, page, re.I | re.S)
            if m:
                price = norm_number(m.group(1))
                if price and price >= 1:
                    snippet = page[max(0, m.start() - 100):m.end() + 100]
                    cur = "USD"
                    if "EUR" in snippet or "€" in snippet:
                        cur = "EUR"
                    elif "GBP" in snippet or "£" in snippet:
                        cur = "GBP"
                    return price, cur, "ebay"
    if "amazon." in host:
        for pat in (
            r'id=["\']priceblock_ourprice["\'][^>]*>.*?([\d.,]+)',
            r'id=["\']priceblock_dealprice["\'][^>]*>.*?([\d.,]+)',
            r'class=["\'][^"\']*a-price-whole["\'][^>]*>([\d,]+)',
            r'"priceAmount"\s*:\s*([\d.]+)',
            r'itemprop=["\']price["\'][^>]*content=["\']([\d.]+)["\']',
        ):
            m = re.search(pat, page, re.I | re.S)
            if m:
                price = norm_number(m.group(1))
                if price and price >= 1:
                    return price, "USD", "amazon"
    return None


def parse_page_html(page: str, url: str = ""):
    for parser in (
        lambda p: parse_domain_specific(p, url),
        parse_json_ld,
        parse_microdata,
        parse_meta,
        parse_title,
    ):
        try:
            res = parser(page)
        except Exception:
            res = None
        if res:
            return res
    return None


def http_get(url: str, timeout: int = 25):
    """HTTP GET with optional proxy rotation and retries (enhanced: pw_proxy)."""

    def _once(proxy):
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": UA,
                "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
                "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.7",
                "Accept-Encoding": "gzip",
            },
        )
        try:
            import pw_proxy as pwx
            opener = pwx.build_opener(proxy)
        except ImportError:
            opener = urllib.request.build_opener()
            if proxy:
                opener.add_handler(
                    urllib.request.ProxyHandler({"http": proxy, "https": proxy})
                )
        with opener.open(req, timeout=timeout) as resp:
            raw = resp.read()
            if resp.headers.get("Content-Encoding") == "gzip" or raw[:2] == b"\x1f\x8b":
                raw = gzip.decompress(raw)
            charset = resp.headers.get_content_charset() or "utf-8"
            return resp.geturl(), raw.decode(charset, "replace")

    try:
        import pw_proxy as pwx
        return pwx.with_retries(_once, label="http_get")
    except ImportError:
        return _once(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY"))


BLOCK_MARKERS = (
    "it seems there is no connection",
    "access denied",
    "ошибка доступа",
    "captcha",
    "are you a robot",
    "доступ ограничен",
)


def looks_blocked(text: str) -> bool:
    low = text.lower()[:4000]
    return any(m in low for m in BLOCK_MARKERS) and len(text) < 6000


def browser_call(args, timeout=180):
    try:
        out = subprocess.run(
            [BROWSER_BIN] + args, capture_output=True, text=True, timeout=timeout
        )
    except FileNotFoundError:
        return {"ok": False, "error": "browser_not_installed"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "browser_timeout"}
    stdout = (out.stdout or "").strip()
    if not stdout:
        return {"ok": False, "error": "browser_no_output", "stderr": (out.stderr or "")[-300:]}
    last = stdout.splitlines()[-1]
    try:
        return json.loads(last)
    except Exception:
        return {"ok": False, "error": "browser_bad_json", "raw": last[:300]}


def browser_price(url: str):
    nav = browser_call(["navigate", url])
    if not nav.get("ok"):
        err = nav.get("error_type") or nav.get("error") or "browser_failed"
        return None, None, "browser", f"браузер: {err}", None
    title = nav.get("title") or ""
    done = parse_title(f"<title>{htmllib.escape(title)}</title>")
    if done:
        return done[0], done[1], "browser-title", None, title
    snap = subprocess.run(
        [BROWSER_BIN, "snapshot", "--text"], capture_output=True, text=True, timeout=180
    )
    text = snap.stdout or ""
    m_title = re.search(r"^title:\s*(.+)$", text, re.M)
    if m_title:
        title = m_title.group(1).strip()
        done = parse_title(f"<title>{htmllib.escape(title)}</title>")
        if done:
            return done[0], done[1], "browser-title", None, title
    if looks_blocked(text):
        return None, None, "browser", "страница закрыта антиботом", title
    m = re.search(r"купить\s+за\s+([\d\s\u00a0]{2,12}?)\s*₽", text, re.I)
    if m:
        price = norm_number(m.group(1))
        if price:
            return price, "RUB", "browser-snapshot", None, title
    return None, None, "browser", "цену в тексте страницы не нашёл — нужен ручной просмотр", title


def wb_api_price(nm: str):
    api = (
        "https://card.wb.ru/cards/v2/detail?appType=1&curr=rub&dest=-1257786"
        "&spp=30&nm=%s" % nm
    )
    final_url, body = http_get(api)
    data = json.loads(body)
    products = (data.get("data") or {}).get("products") or []
    if not products:
        return None
    p = products[0]
    candidates = []
    for size in p.get("sizes") or []:
        pr = size.get("price") or {}
        for key in ("product", "total", "basic"):
            if pr.get(key):
                candidates.append(pr[key] / 100.0)
    for key in ("salePriceU", "priceU"):
        if p.get(key):
            candidates.append(p[key] / 100.0)
    if p.get("salePrice"):
        try:
            candidates.append(float(p["salePrice"]) / 100.0)
        except Exception:
            pass
    vals = [c for c in candidates if c and c >= 10]
    if not vals:
        return None
    return min(vals)


def detect_marketplace(url: str) -> str:
    host = urllib.parse.urlparse(url).netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    for key, name in MARKETPLACES.items():
        if host == key or host.endswith("." + key):
            return name
    return "магазин"


def wb_nm(url: str):
    m = re.search(r"/catalog/(\d{6,12})/", url) or re.search(r"[?&]nm=(\d{6,12})", url)
    return m.group(1) if m else None


def guess_name(url: str, page: str = "") -> str:
    if page:
        m = re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I)
        if m:
            title = htmllib.unescape(re.sub(r"\s+", " ", m.group(1))).strip()
            title = re.sub(
                r"\s*(купить|заказать)\s+(по\s+цене\s+)?за\s+[\d\s\u00a0]+\s*(₽|руб).*$", "", title, flags=re.I
            )
            title = re.sub(r"\s*[\-—|]\s*(интернет-магазин|ozon|wildberries).*$", "", title, flags=re.I)
            low = title.lower()
            bad = ("no connection", "access denied", "доступ ограничен", "captcha", "are you a robot",
                   "ошибка", "загрузка", "loading")
            if len(title) > 3 and not any(b in low for b in bad):
                return title[:160]
    slug = urllib.parse.urlparse(url).path.strip("/").split("/")[-1]
    if slug.lower() in ("", "index.html", "detail.aspx") or slug.isdigit():
        market = detect_marketplace(url)
        nm = wb_nm(url)
        return ("Товар %s" % market) + (" №%s" % nm if nm else "")
    pretty = re.sub(r"[-_]?\d{5,}$", "", slug).replace("-", " ").replace("_", " ").strip()
    pretty = re.sub(r"\s{2,}", " ", pretty)
    if len(pretty) > 3:
        return pretty[0].upper() + pretty[1:160]
    return slug[:80] or url


def browser_mode_ok() -> bool:
    return os.environ.get("PRICEWATCH_NO_BROWSER") != "1"


def record_price(conn, product, price, currency, source):
    conn.execute(
        "INSERT INTO prices (product_id, price, currency, source, checked_at) VALUES (?,?,?,?,?)",
        (product["id"], price, currency, source, now_iso()),
    )
    conn.execute(
        "UPDATE products SET last_price=?, last_currency=?, last_checked=?, last_status='ok',"
        " last_source=?, last_error=NULL WHERE id=?",
        (price, currency, now_iso(), source, product["id"]),
    )
    conn.commit()


def stats_for(conn, pid: int):
    row = conn.execute(
        "SELECT MIN(price) AS mn, MAX(price) AS mx, COUNT(*) AS n FROM prices WHERE product_id=?", (pid,)
    ).fetchone()
    return {"min": row["mn"], "max": row["mx"], "points": row["n"]}


def fetch_one(product, browser_mode: str):
    url = product["url"]
    marketplace = product["marketplace"] or detect_marketplace(url)
    result = {
        "price": None,
        "currency": "RUB",
        "source": None,
        "error": None,
        "needs_look": False,
        "title": None,
    }

    if browser_mode != "always" and browser_mode != "playwright":
        if marketplace == "Wildberries":
            nm = wb_nm(url)
            if nm:
                try:
                    price = wb_api_price(nm)
                    if price:
                        result.update(price=price, currency="RUB", source="wb-api")
                        return result
                except Exception as exc:
                    result["error"] = "api: %s" % exc
        try:
            _, page = http_get(url)
            mt = re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I)
            if mt:
                result["title"] = htmllib.unescape(re.sub(r"\s+", " ", mt.group(1))).strip()
            if looks_blocked(page):
                result["error"] = "сайт закрыл доступ (антибот)"
            else:
                parsed = parse_page_html(page, url)
                if parsed:
                    price, currency, method = parsed
                    result.update(price=price, currency=currency, source=method)
                    return result
                result["error"] = "цену в разметке не нашёл"
        except Exception as exc:
            result["error"] = "http: %s" % exc

    if browser_mode != "never" and marketplace in ("Ozon", "Яндекс Маркет") and browser_mode != "playwright":
        result["error"] = "%s не отдаёт страницу серверным адресам (блок по региону)" % marketplace
        return result

    if browser_mode != "never":
        want_pw = browser_mode == "playwright" or (browser_mode == "auto" and USE_PLAYWRIGHT)
        if want_pw:
            try:
                import pw_playwright as pwp
            except ImportError:
                pwp = None
            if pwp and pwp.available():
                try:
                    import pw_proxy as pwx

                    def _pw_once(proxy):
                        return pwp.fetch_price(url, proxy=proxy)

                    price, currency, source, err, page_title = pwx.with_retries(_pw_once, label="playwright")
                except ImportError:
                    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY")
                    price, currency, source, err, page_title = pwp.fetch_price(url, proxy=proxy)
                except Exception as exc:
                    price = currency = page_title = None
                    source, err = "playwright", str(exc)
                if page_title:
                    result["title"] = page_title
                if price:
                    result.update(price=price, currency=currency, source=source, error=None)
                    return result
                result["error"] = err or result["error"]
            elif browser_mode == "playwright":
                result["error"] = "playwright не установлен (pip install playwright && playwright install chromium)"
                return result

        price, currency, source, err, page_title = browser_price(url)
        if page_title:
            result["title"] = page_title
        if price:
            result.update(price=price, currency=currency, source=source, error=None)
            return result
        result["error"] = err or result["error"]
        result["needs_look"] = "антибот" not in (result["error"] or "")

    return result


def cmd_add(args) -> int:
    conn = connect()
    url = args.url.strip()
    if not url.startswith("http"):
        print("Нужна полная ссылка, начиная с http(s)://", file=sys.stderr)
        return 2
    exists = conn.execute("SELECT id FROM products WHERE url=?", (url,)).fetchone()
    if exists:
        print("Такой товар уже отслеживается, id=%d" % exists["id"])
        return 0
    page = ""
    try:
        _, page = http_get(url)
        if looks_blocked(page):
            page = ""
    except Exception:
        page = ""
    if not page and browser_mode_ok():
        nav = browser_call(["navigate", url])
        if nav.get("ok") and nav.get("title"):
            page = "<title>%s</title>" % htmllib.escape(nav["title"])
    name = args.name or guess_name(url, page)
    marketplace = detect_marketplace(url)
    cur = conn.execute(
        "INSERT INTO products (url, name, marketplace, target_price, created_at) VALUES (?,?,?,?,?)",
        (url, name, marketplace, args.target, now_iso()),
    )
    conn.commit()
    pid = cur.lastrowid
    print("Добавлено id=%d: %s [%s]" % (pid, name, marketplace))
    if marketplace in UNSUPPORTED:
        print(
            "ВНИМАНИЕ: %s блокирует запросы с серверных адресов — автоматически цену "
            "по этой ссылке проверить не получится." % marketplace
        )
    product = get_product(conn, pid)
    res = fetch_one(product, "auto")
    if not args.name and res.get("title"):
        better = guess_name(url, "<title>%s</title>" % htmllib.escape(res["title"]))
        if better and len(better) > 3 and better != name:
            conn.execute("UPDATE products SET name=? WHERE id=?", (better, pid))
            conn.commit()
            print("Название: %s" % better)
    if res["price"]:
        record_price(conn, product, res["price"], res["currency"], res["source"])
        print("Стартовая цена: %s %s (%s)" % (fmt_price(res["price"]), res["currency"], res["source"]))
    else:
        print("Стартовую цену не получил: %s" % res["error"])
    return 0


def cmd_check(args) -> int:
    conn = connect()
    where, params = "WHERE active=1", []
    if args.id:
        where += " AND id=?"
        params.append(args.id)
    products = conn.execute("SELECT * FROM products %s ORDER BY id" % where, params).fetchall()
    if not products:
        print(json.dumps({"checked": 0, "alerts": [], "errors": [], "note": "нет товаров"}, ensure_ascii=False))
        return 0

    alerts, errors, results = [], [], []
    skipped = []
    try:
        inter_delay = float(os.environ.get("PRICEWATCH_DELAY", "0") or "0")
    except ValueError:
        inter_delay = 0.0
    for idx, p in enumerate(products):
        if idx > 0 and inter_delay > 0:
            import time as _time
            _time.sleep(inter_delay)
        if (p["marketplace"] or "") in UNSUPPORTED and args.browser != "playwright":
            conn.execute(
                "UPDATE products SET last_status='unsupported', last_error=? WHERE id=?",
                ("маркетплейс блокирует серверные адреса", p["id"]),
            )
            conn.commit()
            skipped.append({"id": p["id"], "name": p["name"], "marketplace": p["marketplace"]})
            continue
        prev = conn.execute(
            "SELECT price, currency FROM prices WHERE product_id=? ORDER BY checked_at DESC, id DESC LIMIT 1",
            (p["id"],),
        ).fetchone()
        res = fetch_one(p, args.browser)
        if not res["price"]:
            conn.execute(
                "UPDATE products SET last_checked=?, last_status=?, last_error=? WHERE id=?",
                (now_iso(), "needs_look" if res["needs_look"] else "error", res["error"], p["id"]),
            )
            conn.commit()
            errors.append(
                {
                    "id": p["id"],
                    "name": p["name"],
                    "url": p["url"],
                    "marketplace": p["marketplace"],
                    "error": res["error"],
                    "needs_look": res["needs_look"],
                }
            )
            continue
        record_price(conn, p, res["price"], res["currency"], res["source"])
        st = stats_for(conn, p["id"])
        item = {
            "id": p["id"],
            "name": p["name"],
            "url": p["url"],
            "marketplace": p["marketplace"],
            "price": res["price"],
            "currency": res["currency"],
            "source": res["source"],
            "min": st["min"],
            "max": st["max"],
            "points": st["points"],
            "target": p["target_price"],
        }
        reasons = []
        if prev and prev["currency"] == res["currency"] and prev["price"] > 0:
            delta = prev["price"] - res["price"]
            pct = delta / prev["price"] * 100
            item["prev"] = prev["price"]
            item["delta"] = round(delta, 2)
            item["pct"] = round(pct, 1)
            if delta > 0 and pct >= args.min_drop:
                reasons.append("drop")
        if p["target_price"] and res["price"] <= p["target_price"]:
            reasons.append("target")
        if reasons:
            item["reasons"] = reasons
            alerts.append(item)
        results.append(item)

    conn.execute(
        "INSERT INTO meta (key, value) VALUES ('last_check', ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (now_iso(),),
    )
    conn.commit()

    if args.chat:
        print(chat_text(alerts, errors))
        return 0

    if args.json:
        print(
            json.dumps(
                {
                    "checked": len(products) - len(skipped),
                    "alerts": alerts,
                    "errors": errors,
                    "items": results,
                    "skipped": skipped,
                },
                ensure_ascii=False,
                indent=1,
            )
        )
        return 0

    print("Проверено товаров: %d" % len(products))
    for it in results:
        line = "  #%d %s — %s %s" % (it["id"], it["name"][:50], fmt_price(it["price"]), it["currency"])
        if it.get("prev"):
            line += " (было %s, %+0.0f%%)" % (fmt_price(it["prev"]), -it["pct"])
        print(line)
    for a in alerts:
        print("СНИЖЕНИЕ: #%d %s -> %s" % (a["id"], a["name"][:50], fmt_price(a["price"])))
    for e in errors:
        print("НЕ ПРОВЕРЕНО: #%d %s — %s" % (e["id"], e["name"][:40], e["error"]))
    return 0


def cmd_list(args) -> int:
    conn = connect()
    rows = conn.execute("SELECT * FROM products ORDER BY active DESC, id").fetchall()
    if not rows:
        print("Список пуст. Добавьте товар: pricewatch.py add <ссылка>")
        return 0
    for r in rows:
        st = stats_for(conn, r["id"])
        flag = "" if r["active"] else " [выключен]"
        print(
            "#%d %s%s\n   %s\n   сейчас: %s %s | мин: %s | точек: %d | проверено: %s (%s)"
            % (
                r["id"],
                r["name"],
                flag,
                r["url"],
                fmt_price(r["last_price"]),
                r["last_currency"] or "",
                fmt_price(st["min"]),
                st["points"],
                r["last_checked"] or "—",
                r["last_status"] or "—",
            )
        )
    return 0


def cmd_history(args) -> int:
    conn = connect()
    p = get_product(conn, args.id)
    if not p:
        print("Нет товара с id=%d" % args.id, file=sys.stderr)
        return 1
    rows = conn.execute(
        "SELECT price, currency, source, checked_at FROM prices WHERE product_id=? ORDER BY checked_at",
        (args.id,),
    ).fetchall()
    print("%s\n%s" % (p["name"], p["url"]))
    if not rows:
        print("История пуста.")
        return 0
    for r in rows:
        print("  %s  %10s %s  (%s)" % (r["checked_at"][:16].replace("T", " "), fmt_price(r["price"]), r["currency"], r["source"]))
    return 0


def cmd_set(args) -> int:
    conn = connect()
    p = get_product(conn, args.id)
    if not p:
        print("Нет товара с id=%d" % args.id, file=sys.stderr)
        return 1
    record_price(conn, p, float(args.price), args.currency or (p["last_currency"] or "RUB"), args.source)
    print("Записано: #%d %s = %s %s" % (p["id"], p["name"], fmt_price(args.price), args.currency or ""))
    return 0


def cmd_watch(args) -> int:
    conn = connect()
    conn.execute("UPDATE products SET active=? WHERE id=?", (1 if args.state == "on" else 0, args.id))
    conn.commit()
    print("Наблюдение %s для #%d" % ("включено" if args.state == "on" else "выключено", args.id))
    return 0


def cmd_rename(args) -> int:
    conn = connect()
    conn.execute("UPDATE products SET name=? WHERE id=?", (args.name, args.id))
    conn.commit()
    print("Переименовано: #%d -> %s" % (args.id, args.name))
    return 0


def cmd_remove(args) -> int:
    conn = connect()
    conn.execute("DELETE FROM prices WHERE product_id=?", (args.id,))
    conn.execute("DELETE FROM products WHERE id=?", (args.id,))
    conn.commit()
    print("Удалено: #%d" % args.id)
    return 0


def cmd_report(args) -> int:
    conn = connect()
    rows = conn.execute("SELECT * FROM products WHERE active=1 ORDER BY id").fetchall()
    if not rows:
        print("Ничего не отслеживается.")
        return 0
    print("Отслеживается товаров: %d" % len(rows))
    for r in rows:
        st = stats_for(conn, r["id"])
        line = "#%d %s — сейчас %s %s" % (r["id"], r["name"][:60], fmt_price(r["last_price"]), r["last_currency"] or "")
        if st["min"] and r["last_price"] and r["last_price"] > st["min"]:
            line += ", минимум был %s" % fmt_price(st["min"])
        elif st["min"] == r["last_price"]:
            line += " (это минимум за всё время)"
        print(line + "\n   " + r["url"])
    return 0


def cmd_export(args) -> int:
    conn = connect()
    path = args.csv or os.path.join(BASE_DIR, "data", "price_history.csv")
    rows = conn.execute(
        "SELECT p.id, p.name, p.url, pr.price, pr.currency, pr.source, pr.checked_at "
        "FROM prices pr JOIN products p ON p.id=pr.product_id ORDER BY p.id, pr.checked_at"
    ).fetchall()
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["id", "товар", "ссылка", "цена", "валюта", "источник", "проверено"])
        for r in rows:
            w.writerow([r["id"], r["name"], r["url"], r["price"], r["currency"], r["source"], r["checked_at"]])
    print("CSV сохранён: %s (строк: %d)" % (path, len(rows)))
    return 0


def cmd_status(args) -> int:
    conn = connect()
    row = conn.execute("SELECT value FROM meta WHERE key='last_check'").fetchone()
    total = conn.execute("SELECT COUNT(*) AS c FROM products WHERE active=1").fetchone()["c"]
    pts = conn.execute("SELECT COUNT(*) AS c FROM prices").fetchone()["c"]
    print("Активных товаров: %d | точек истории: %d" % (total, pts))
    print("Последняя проверка: %s" % (row["value"] if row else "ещё не было"))
    return 0


def chat_text(alerts, errors):
    lines = []
    for a in alerts:
        head = "%s — %s ₽" % (a["name"], fmt_price(a["price"]))
        if "drop" in a.get("reasons", []):
            head = "🔻 " + head + " (%+d ₽, %+0.0f%%)" % (-a["delta"], -a["pct"])
            sub = "Было %s ₽" % fmt_price(a.get("prev"))
            if a.get("min") and a["min"] < a["price"]:
                sub += ", минимум за всё время %s ₽" % fmt_price(a["min"])
            head += "\n" + sub
        elif "target" in a.get("reasons", []):
            head = "🎯 " + head + " — дошло до твоей цены"
        lines.append(head + "\n" + a["url"])
    if alerts:
        lines.append("Отслеживание продолжается. Сказать «хватит» — сниму с наблюдения.")
    if errors:
        blocked = [e for e in errors if e.get("needs_look") is False]
        if blocked:
            lines.append(
                "Не смог проверить: " + ", ".join("%s (#%d)" % (e["name"][:40], e["id"]) for e in blocked)
            )
    return "\n\n".join(lines)


def fmt_price(value):
    if value is None:
        return "—"
    if float(value).is_integer():
        return "{:,.0f}".format(value).replace(",", " ")
    return "{:,.2f}".format(value).replace(",", " ").replace(".", ",")


def build_parser():
    ap = argparse.ArgumentParser(prog="pricewatch", description="Отслеживание цен на товары")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("add", help="добавить товар по ссылке")
    p.add_argument("url")
    p.add_argument("--name", default=None)
    p.add_argument("--target", type=float, default=None)
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("list", help="список товаров")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("check", help="проверить цены")
    p.add_argument("--id", type=int, default=None)
    p.add_argument("--json", action="store_true")
    p.add_argument(
        "--browser",
        choices=["auto", "never", "always", "playwright"],
        default="auto",
        help="auto|never|always; playwright = optional Playwright backend",
    )
    p.add_argument("--min-drop", type=float, default=0.5)
    p.add_argument("--chat", action="store_true")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("history")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_history)

    p = sub.add_parser("set")
    p.add_argument("id", type=int)
    p.add_argument("price", type=float)
    p.add_argument("--currency", default=None)
    p.add_argument("--source", default="manual")
    p.set_defaults(func=cmd_set)

    p = sub.add_parser("watch")
    p.add_argument("id", type=int)
    p.add_argument("state", choices=["on", "off"])
    p.set_defaults(func=cmd_watch)

    p = sub.add_parser("rename")
    p.add_argument("id", type=int)
    p.add_argument("name")
    p.set_defaults(func=cmd_rename)

    p = sub.add_parser("remove")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_remove)

    p = sub.add_parser("report")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("export")
    p.add_argument("--csv", default=None)
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("status")
    p.set_defaults(func=cmd_status)
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
