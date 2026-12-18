# Enhanced features

This branch adds **optional** capabilities on top of the stdlib core.

## Playwright backend

Real Chromium via [Playwright](https://playwright.dev/python/) when HTTP parsing is not enough (Amazon, protected AliExpress, Avito, etc.).

### Install

```bash
pip install -r requirements-enhanced.txt
playwright install chromium
```

### Enable

```bash
# one-shot
python3 pricewatch.py check --browser playwright

# or default for this environment
export PRICEWATCH_USE_PLAYWRIGHT=1
python3 pricewatch.py check --browser auto
```

Proxy (optional):

```bash
export HTTPS_PROXY=http://user:pass@host:port
python3 pricewatch.py check --browser playwright
```

### Behaviour

1. HTTP + structured data (same as `main`) runs first unless `--browser playwright` / `--browser always`.
2. If Playwright is requested and installed, Chromium opens the product page, waits briefly for JS, then extracts price from title / body text.
3. If Playwright is missing and you passed `--browser playwright`, you get a clear error instead of a silent fallback.

The sandbox binary (`PRICEWATCH_BROWSER` / `genteam-browser`) remains available as the non-Playwright browser path.

## What is still on the roadmap here

- Proxy list rotation + backoff
- Plugin parsers per domain
- Webhooks
- Docker image
