# Instructions for AI agents using pricewatch

This document is written for an AI agent (or scheduled automation) that runs `pricewatch.py`.
Follow it unless the human gives conflicting instructions.

## Defaults (safe path)

1. Prefer the **stdlib HTTP path**. Do **not** enable Playwright or proxies unless needed.
2. Default command for periodic checks:

```bash
python3 pricewatch.py check --json
```

3. Report results in JSON (`--json`) or chat text (`--chat`) as the human prefers.
4. Never invent prices. If the tool returns an error, say so and offer `set` (manual price) or a different backend.

## When to use Playwright

Use Playwright **only** when one of these is true:

- The human explicitly asks for a browser / Playwright.
- A previous `check` for that product returned an anti-bot / access / empty-markup error, and the marketplace is known to be JS-heavy (Amazon, AliExpress, Avito, some international shops).
- Env already has `PRICEWATCH_USE_PLAYWRIGHT=1` (human configured the job that way).

Commands:

```bash
# one-shot
python3 pricewatch.py check --id <ID> --browser playwright --json

# or for the whole active list
python3 pricewatch.py check --browser playwright --json
```

Prerequisites (human must have done once on the host):

```bash
pip install -r requirements-enhanced.txt
playwright install chromium
```

If Playwright is not installed and the human asked for it, report the install commands; do **not** silently fall back without saying so.

Do **not** use Playwright for Wildberries when the public API works (`source: wb-api`).

## When to use proxies

Use proxies **only** when:

- The human provided a proxy list or a proxy file path, **or**
- Checks are failing with region / rate-limit / block errors and the human agreed to use proxies.

Environment:

```bash
# list
export PRICEWATCH_PROXIES="http://user:pass@host1:8080,http://host2:3128"

# or file (one URL per line)
export PRICEWATCH_PROXY_FILE=/path/to/proxies.txt

# optional tuning
export PRICEWATCH_RETRIES=3
export PRICEWATCH_RETRY_DELAY=1.5
export PRICEWATCH_RETRY_BACKOFF=2.0
export PRICEWATCH_DELAY=2          # pause between products
```

Never invent proxy credentials. Never scrape free proxy lists into the env without the human’s request.

## Decision tree for a failed check

```
check failed?
  ├─ marketplace is Ozon or Яндекс Маркет
  │     └─ without Playwright: mark unsupported; offer manual `set`
  │     └─ with human OK for Playwright: retry --browser playwright
  ├─ error mentions anti-bot / captcha / access denied
  │     └─ if proxies configured → retry (retries already rotate proxies)
  │     └─ if Playwright allowed → retry --browser playwright
  │     └─ else → report failure; offer manual set or human intervention
  ├─ error is transient network / timeout
  │     └─ retries already applied; if still failing, report
  └─ price not found in markup
        └─ try Playwright if allowed; else manual set / different URL
```

## Adding and managing products

```bash
python3 pricewatch.py add "<url>" [--target 4990] [--name "Short name"]
python3 pricewatch.py list
python3 pricewatch.py history <id>
python3 pricewatch.py set <id> <price> [--currency RUB]
python3 pricewatch.py watch <id> on|off
python3 pricewatch.py remove <id>
python3 pricewatch.py report
python3 pricewatch.py export --csv /path/out.csv
```

## Branch awareness

- **`main`**: stdlib only. No Playwright module. Proxies via standard `HTTP(S)_PROXY` only.
- **`enhanced`**: Playwright + `pw_proxy` rotation + plugin parsers + this file.

If the working tree is `main` and the human needs Playwright, checkout `enhanced` first (or tell the human).

## What not to do

- Do not install system packages or browsers unless the human asked.
- Do not enable `PRICEWATCH_USE_PLAYWRIGHT=1` globally without being asked.
- Do not pretend a blocked marketplace returned a real price.
- Do not parallelize hundreds of Playwright sessions; checks are sequential by design.
- Do not commit secrets (proxy passwords) into the repo; use env or a local file outside git.

## Minimal agent checklist before a scheduled run

1. Correct branch (`enhanced` if Playwright/proxies needed).
2. Env for proxies only if provided by the human.
3. `check --json` (or `--chat`).
4. Summarize alerts and errors; do not hide failures.

## Plugin parsers

On the `enhanced` branch, domain-specific extraction is modular under `parsers/`.
You do **not** need to choose a plugin manually — `check` / `add` use them automatically when the host matches.

If a new shop repeatedly fails markup extraction, suggest adding `parsers/<shop>.py` (see `parsers/README.md`) rather than hard-coding regex into the core script.
