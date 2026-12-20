# Changelog

All notable changes to this project will be documented in this file.

## [enhanced] — unreleased

### Added
- Optional **Playwright** browser backend (`pw_playwright.py`).
  - `--browser playwright` or `PRICEWATCH_USE_PLAYWRIGHT=1`
  - Uses Chromium; respects proxy settings
  - Core remains importable without Playwright installed
- **Proxy rotation + retries** (`pw_proxy.py`, stdlib-only)
  - `PRICEWATCH_PROXIES`, `PRICEWATCH_PROXY_FILE`
  - `PRICEWATCH_RETRIES`, `PRICEWATCH_RETRY_DELAY`, `PRICEWATCH_RETRY_BACKOFF`
  - `PRICEWATCH_DELAY` between products during `check`
- `requirements-enhanced.txt`
- `docs/ENHANCED.md`, `docs/BRANCHES.md`

## [0.1.1] — 2026-12-19 (main)

### Added
- Lightweight domain-specific price extractors for AliExpress, Etsy, eBay and Amazon (still stdlib-only).
- Broader marketplace detection (aliexpress.com, etsy.com, ebay.*, amazon.*, avito.ru).
- Improved title parsing for USD / EUR / GBP / CNY price patterns.

## [0.1.0] — 2026-12-17

### Added
- Initial public release.
