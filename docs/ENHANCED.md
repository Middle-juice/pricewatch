# Enhanced features

This branch adds **optional** capabilities on top of the stdlib core.

## Who enables what?

Nothing is automatic beyond the usual HTTP path.

| Feature | How to enable | Who decides |
|---------|---------------|-------------|
| Playwright | `--browser playwright` **or** `PRICEWATCH_USE_PLAYWRIGHT=1` | You / agent prompt / cron env |
| Proxy list | `PRICEWATCH_PROXIES` or `PRICEWATCH_PROXY_FILE` | You / agent environment |
| Retries | `PRICEWATCH_RETRIES` (default 3) | Env |
| Delay between products | `PRICEWATCH_DELAY=2` (seconds) | Env |

An AI agent will only use Playwright or proxies if you put that into its instructions or the shell environment of the scheduled job. The agent does **not** install packages or invent proxy lists on its own.

## Playwright backend

Real Chromium via [Playwright](https://playwright.dev/python/) when HTTP parsing is not enough.

### Install

```bash
pip install -r requirements-enhanced.txt
playwright install chromium
```

### Enable

```bash
python3 pricewatch.py check --browser playwright

# or
export PRICEWATCH_USE_PLAYWRIGHT=1
python3 pricewatch.py check --browser auto
```

## Proxy rotation + retries

Still **stdlib-only** (`pw_proxy.py`). No extra pip packages.

### Configure proxies

```bash
# comma-separated list
export PRICEWATCH_PROXIES="http://user:pass@host1:8080,http://host2:3128"

# or a file (one URL per line, # comments allowed)
export PRICEWATCH_PROXY_FILE=/path/to/proxies.txt

# classic single proxy still works
export HTTPS_PROXY=http://user:pass@host:port
```

### Retry policy

```bash
export PRICEWATCH_RETRIES=3          # attempts per request (1–10, default 3)
export PRICEWATCH_RETRY_DELAY=1.5    # base sleep seconds (default 1.5)
export PRICEWATCH_RETRY_BACKOFF=2.0  # multiplier each attempt (default 2.0)
export PRICEWATCH_DELAY=2            # pause between products during `check`
```

On each attempt the next proxy in the list is used (round-robin). Retries apply to HTTP fetches and to Playwright fetches.

## Product limits

There is **no hard-coded limit** on how many products you can track. Practical bounds:

- SQLite handles thousands of rows easily
- Checks run **sequentially** (time ≈ N × seconds per product)
- Playwright is slower per product than plain HTTP
- Site rate limits matter more than the database

For personal use (tens to a few hundred links) this is fine. Use `PRICEWATCH_DELAY` and proxies when scaling up.

## Roadmap on this branch

- [x] Playwright backend
- [x] Proxy rotation + retry/backoff
- [ ] Plugin parsers per domain
- [ ] Webhooks
- [ ] Docker image
