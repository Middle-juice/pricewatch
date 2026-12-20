# Enhanced features

This branch adds **optional** capabilities on top of the stdlib core.

**AI agents:** follow **`docs/AGENT.md`**. The agent chooses HTTP → proxies → Playwright on its own and asks the user only when a resource is missing (e.g. no proxy file, Playwright not installed).

---

## Feature overview

| Feature | How it is activated | Notes |
|---------|---------------------|--------|
| HTTP + plugin parsers | Always (default `check` / `add`) | `parsers/` auto-matched by host |
| Proxy rotation + retries | Env already has proxies, or agent sets retry vars | `pw_proxy.py`, stdlib-only |
| Playwright | Agent uses `--browser playwright` after HTTP failure on hard sites, or env `PRICEWATCH_USE_PLAYWRIGHT=1` | Needs `pip install` + `playwright install chromium` once |
| Inter-product delay | `PRICEWATCH_DELAY` (seconds) | Useful for large lists |

---

## Playwright

```bash
pip install -r requirements-enhanced.txt
playwright install chromium

python3 pricewatch.py check --browser playwright
# or single product:
python3 pricewatch.py check --id 3 --browser playwright --json
```

Proxy for Playwright: same `PRICEWATCH_PROXIES` / `HTTPS_PROXY` as HTTP.

---

## Proxy rotation + retries

Still **stdlib-only** (`pw_proxy.py`).

```bash
export PRICEWATCH_PROXIES="http://user:pass@host1:8080,http://host2:3128"
# or
export PRICEWATCH_PROXY_FILE=/path/to/proxies.txt

export PRICEWATCH_RETRIES=3
export PRICEWATCH_RETRY_DELAY=1.5
export PRICEWATCH_RETRY_BACKOFF=2.0
export PRICEWATCH_DELAY=2
```

On each attempt the next proxy is used (round-robin). Applies to HTTP and Playwright fetches.

---

## Plugin parsers

Modules in `parsers/` export `HOSTS` and `parse(page, url)`. They are discovered automatically and run before generic JSON-LD/meta/title parsers.

See `parsers/README.md`. Adding a shop = new file, no core change.

---

## Product limits

No hard-coded limit. Checks are sequential. Time ≈ N × seconds per product (higher with Playwright). Use `PRICEWATCH_DELAY` and proxies when scaling.

---

## Webhooks

Optional outbound notifications after `check` when there are alerts (and optionally errors).

```bash
export PRICEWATCH_WEBHOOK_URL="https://example.com/hook"
# optional shared secret header
export PRICEWATCH_WEBHOOK_TOKEN="secret"

python3 pricewatch.py check --json --webhook
# or always send when URL is set:
export PRICEWATCH_WEBHOOK_AUTO=1
python3 pricewatch.py check --json
```

Payload is JSON: `{ "event", "checked_at", "alerts", "errors", "skipped", "alert_count", "error_count" }`.

---

## Roadmap

- [x] Playwright backend
- [x] Proxy rotation + retry/backoff
- [x] Plugin parsers (`parsers/`)
- [x] Autonomous agent playbook (`docs/AGENT.md`)
- [x] Webhooks
- [ ] Docker image
