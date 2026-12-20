# Changelog

All notable changes to this project will be documented in this file.

## [enhanced] — unreleased

### Added
- **Telegram** (`pw_telegram.py`) — Bot API alerts; `--telegram` / `PRICEWATCH_TELEGRAM_AUTO`
- **Webhooks** (`pw_webhook.py`) — POST JSON on alerts; `--webhook` / `PRICEWATCH_WEBHOOK_AUTO`
- **Agent instructions** rewritten for autonomous operation (`docs/AGENT.md`)
- Optional **Playwright** browser backend (`pw_playwright.py`)
- **Proxy rotation + retries** (`pw_proxy.py`, stdlib-only)
- **Plugin parsers** package (`parsers/`)
- `requirements-enhanced.txt`, `docs/ENHANCED.md`, `docs/BRANCHES.md`

## [0.1.1] — 2026-12-19 (main)

### Added
- Lightweight domain-specific price extractors for AliExpress, Etsy, eBay and Amazon
- Broader marketplace detection

## [0.1.0] — 2026-12-17

### Added
- Initial public release.
