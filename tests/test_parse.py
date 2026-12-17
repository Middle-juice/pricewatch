#!/usr/bin/env python3
"""Проверка разбора цен на разных типах разметки: python3 tests/test_parse.py"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import pricewatch as pw  # noqa: E402

CASES = [
    (
        "JSON-LD Offer",
        '<html><head><title>Товар</title><script type="application/ld+json">'
        '{"@context":"https://schema.org","@type":"Product","name":"X",'
        '"offers":{"@type":"Offer","price":"1234.00","priceCurrency":"RUB"}}'
        "</script></head><body></body></html>",
        1234.0,
        "RUB",
        "json-ld",
    ),
    (
        "JSON-LD @graph + AggregateOffer",
        '<html><head><script type="application/ld+json">{"@graph":['
        '{"@type":"BreadcrumbList"},{"@type":"Product","offers":{"@type":"AggregateOffer",'
        '"lowPrice":4990,"highPrice":6990,"priceCurrency":"RUB"}}]}</script></head></html>',
        4990.0,
        "RUB",
        "json-ld",
    ),
    (
        "microdata",
        '<html><head><title>Товар</title></head><body><div itemscope itemtype="http://schema.org/Product">'
        '<meta itemprop="price" content="2 499">₽</div></body></html>',
        2499.0,
        "RUB",
        "microdata",
    ),
    (
        "og:price",
        '<html><head><meta property="og:price:amount" content="899.00">'
        '<meta property="og:price:currency" content="RUB"><title>Товар</title></head></html>',
        899.0,
        "RUB",
        "meta",
    ),
    (
        "title Wildberries",
        "<html><head><title>Наушники беспроводные Pro 1560826374 купить за 559 ₽ "
        "в интернет‑магазине Wildberries</title></head><body></body></html>",
        559.0,
        "RUB",
        "title",
    ),
    (
        "запятая и пробелы",
        '<html><head><script type="application/ld+json">{"@type":"Offer","price":"12 345,50",'
        '"priceCurrency":"RUB"}</script></head></html>',
        12345.5,
        "RUB",
        "json-ld",
    ),
]

fails = 0
for name, page, want_price, want_cur, want_src in CASES:
    got = pw.parse_page_html(page)
    ok = got is not None and abs(got[0] - want_price) < 0.01 and got[1] == want_cur
    print(("OK   " if ok else "FAIL ") + name + " -> " + repr(got))
    if not ok:
        fails += 1

# URL-хелперы
assert pw.wb_nm("https://www.wildberries.ru/catalog/1560826374/detail.aspx") == "1560826374"
assert pw.wb_nm("https://www.wildberries.ru/catalog/0/search.aspx?nm=12345678") == "12345678"
assert pw.detect_marketplace("https://www.ozon.ru/product/x-123/") == "Ozon"
assert pw.detect_marketplace("https://market.yandex.ru/product--x/1") == "Яндекс Маркет"
assert pw.detect_marketplace("https://example.com/item/1") == "магазин"
print("URL-хелперы: OK")

print("\nПровалов: %d" % fails)
sys.exit(1 if fails else 0)
