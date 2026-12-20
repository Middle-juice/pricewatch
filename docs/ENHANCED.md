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
| Webhooks | `PRICEWATCH_WEBHOOK_URL` + `--webhook` / `AUTO` | JSON POST |
| Telegram | Bot token + chat id + `--telegram` / `AUTO` | Bot API |

---

## Playwright

```bash
pip install -r requirements-enhanced.txt
playwright install chromium

python3 pricewatch.py check --browser playwright
```

---

## Proxy rotation + retries

```bash
export PRICEWATCH_PROXIES="http://user:pass@host1:8080,http://host2:3128"
export PRICEWATCH_RETRIES=3
export PRICEWATCH_DELAY=2
```

---

## Plugin parsers

Modules in `parsers/` export `HOSTS` and `parse(page, url)`. Auto-discovered. See `parsers/README.md`.

---

## Webhooks

```bash
export PRICEWATCH_WEBHOOK_URL="https://example.com/hook"
export PRICEWATCH_WEBHOOK_TOKEN="secret"
python3 pricewatch.py check --json --webhook
# or
export PRICEWATCH_WEBHOOK_AUTO=1
```

---

## Telegram

```bash
# 1) Create a bot with @BotFather → copy token
# 2) Message the bot, then get chat_id via getUpdates:
#    curl "https://api.telegram.org/bot<TOKEN>/getUpdates"

export PRICEWATCH_TELEGRAM_BOT_TOKEN="123456:AA..."
export PRICEWATCH_TELEGRAM_CHAT_ID="123456789"   # or @channel

python3 pricewatch.py check --json --telegram

# auto on every check with alerts:
export PRICEWATCH_TELEGRAM_AUTO=1
python3 pricewatch.py check --json
```

Optional: `PRICEWATCH_TELEGRAM_ON_ERRORS=1` to notify when only errors (no price drops).

---

## Product limits

No hard-coded limit. Checks are sequential. Use `PRICEWATCH_DELAY` and proxies when scaling.

---

## Roadmap

- [x] Playwright backend
- [x] Proxy rotation + retry/backoff
- [x] Plugin parsers (`parsers/`)
- [x] Autonomous agent playbook (`docs/AGENT.md`)
- [x] Webhooks
- [x] Telegram notifications
- [ ] Docker image
