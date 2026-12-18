# Changelog

All notable changes to this project will be documented in this file.

## [enhanced] — unreleased

### Added
- Optional **Playwright** browser backend (`pw_playwright.py`).
  - `--browser playwright` or `PRICEWATCH_USE_PLAYWRIGHT=1`
  - Uses Chromium; respects `HTTP(S)_PROXY`
  - Core remains importable without Playwright installed
- `requirements-enhanced.txt`
- `docs/ENHANCED.md` — how to install and enable Playwright
- `docs/BRANCHES.md` — main vs enhanced strategy

## [0.1.1] — 2026-12-19 (main)

### Added
- Lightweight domain-specific price extractors for AliExpress, Etsy, eBay and Amazon (still stdlib-only).
- Broader marketplace detection (aliexpress.com, etsy.com, ebay.*, amazon.*, avito.ru).
- Improved title parsing for USD / EUR / GBP / CNY price patterns.

### Notes
- These extractors improve success rate on friendly pages but do not bypass strong anti-bot. Proxies + browser remain recommended for Amazon / Avito / heavily protected AliExpress pages.

## [0.1.0] — 2026-12-17

### Added
- Initial public release.
- SQLite-backed price history and product management.
- Wildberries public API support.
- Generic HTML parsing (JSON-LD, microdata, Open Graph / product meta, title patterns).
- Optional browser fallback for sites that block server requests.
- CLI with `add`, `list`, `check` (JSON / chat modes), `history`, `set`, `watch`, `rename`, `remove`, `report`, `export`, `status`.
- Offline parser tests.
- PolyForm Noncommercial License 1.0.0.
- Bilingual documentation (English + Russian).

### Notes
- Ozon and Yandex Market are treated as unsupported for automatic checks due to strong anti-bot and region restrictions. Manual price entry remains available.
