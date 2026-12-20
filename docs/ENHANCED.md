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
| Plugin parsers | automatic when `parsers/` is present | no flag needed |

Full agent playbook: **`docs/AGENT.md`**.

An AI agent will only use Playwright or proxies if you put that into its instructions or the shell environment of the scheduled job. The agent does **not** install packages or invent proxy lists on its own.

## Playwright backend

```bash
pip install -r requirements-enhanced.txt
playwright install chromium
python3 pricewatch.py check --browser playwright
```

## Proxy rotation + retries

```bash
export PRICEWATCH_PROXIES="http://user:pass@host1:8080,http://host2:3128"
export PRICEWATCH_RETRIES=3
export PRICEWATCH_DELAY=2
python3 pricewatch.py check --json
```

## Plugin parsers

Domain extractors live in `parsers/` as small modules (`HOSTS` + `parse(page, url)`).
They are auto-discovered and run before the generic HTML parsers.

See `parsers/README.md`. To add a shop, drop a new file in that folder — no core edits required.

## Product limits

No hard-coded limit. Checks are sequential. Use `PRICEWATCH_DELAY` and proxies when scaling.

## Roadmap on this branch

- [x] Playwright backend
- [x] Proxy rotation + retry/backoff
- [x] Plugin parsers per domain (`parsers/` package)
- [x] Agent instructions (`docs/AGENT.md`)
- [ ] Webhooks
- [ ] Docker image
