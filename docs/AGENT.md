# Instructions for AI agents using pricewatch

You operate **pricewatch** on behalf of the user. Act autonomously: choose backends, retries, and reporting yourself. Ask the user **only** when a required resource is missing or a decision is irreversible/ambiguous.

Read this file together with `docs/ENHANCED.md` when on the `enhanced` branch.

---

## Goals

1. Keep product prices up to date.
2. Prefer the lightest method that works (HTTP → plugins → browser).
3. Surface real price drops and target hits; never invent prices.
4. Minimize noise: silent when nothing changed; clear when something failed.

---

## Default behaviour (no user prompt needed)

On a scheduled or routine check:

```bash
python3 pricewatch.py check --json
```

Interpretation of JSON:

- `alerts` → notify the user (chat-friendly summary).
- `errors` → classify (see decision tree below); retry with a stronger backend if appropriate; only then escalate.
- empty alerts + empty errors → nothing to say (or a one-line “all quiet” if the user expects a heartbeat).

Use `check --chat` when the channel is a messenger and you only need the human-readable block.

---

## Choosing a fetch backend (autonomous)

Try in this order. Escalate only after failure.

| Step | When | How |
|------|------|-----|
| 1. HTTP + plugins | Always first | default `check` / `add` |
| 2. Retry with proxies | HTTP failed with block / timeout / region error **and** proxies are already configured in the environment | same command; `pw_proxy` rotates automatically |
| 3. Playwright | After step 1–2 still fail, **or** marketplace is known JS-heavy (Amazon, AliExpress, Avito, similar) and last error was anti-bot / empty markup | `check --browser playwright` (or `--id N --browser playwright`) |
| 4. Manual / user | Price still unknown, or required resource missing | ask the user (see “When to ask the user”) |

**Wildberries:** prefer the built-in API (`source: wb-api`). Do not open Playwright for WB unless the API path repeatedly fails.

**Ozon / Yandex Market:** without Playwright they are often blocked. After one failed HTTP attempt, try Playwright if it is available; otherwise explain the limit and offer `set <id> <price>` or a Wildberries mirror URL.

Do **not** set `PRICEWATCH_USE_PLAYWRIGHT=1` permanently unless the user’s environment is dedicated to hard sites and that is clearly appropriate. Prefer per-run `--browser playwright`.

---

## Proxies (autonomous use)

If `PRICEWATCH_PROXIES`, `PRICEWATCH_PROXY_FILE`, or `HTTP(S)_PROXY` is already set — use them. Retries and rotation are automatic.

Suggested defaults when proxies exist and sites are flaky:

```bash
export PRICEWATCH_RETRIES=3
export PRICEWATCH_RETRY_DELAY=1.5
export PRICEWATCH_RETRY_BACKOFF=2.0
export PRICEWATCH_DELAY=1   # pause between many products
```

You may set these for the process if not already set and checks are failing due to rate limits.

---

## Decision tree after a failed product check

```
error type?
│
├─ transient network / timeout
│     → rely on built-in retries; if still failing, one more full check later or escalate
│
├─ anti-bot / captcha / access denied / empty page
│     → if proxies configured: already retried via rotation
│     → if Playwright available: retry that product with --browser playwright
│     → else: ask user (proxies and/or Playwright install) OR offer manual set
│
├─ Ozon / Яндекс Маркет without working browser path
│     → explain region/anti-bot limit briefly
│     → offer: manual set, same SKU on Wildberries, or enable Playwright
│
└─ price not found in markup (page loaded)
      → try Playwright once if available
      → else ask user for a price snapshot or a better URL
```

Never report a guessed price. Source in the tool output is authoritative.

---

## When to ask the user

Ask only if you cannot proceed usefully without them.

| Situation | What to say (tone) |
|-----------|-------------------|
| Playwright needed but not installed | Explain that the site blocks simple HTTP; give exact install commands; ask whether to install / use another method. |
| Proxies would help but none configured | Explain blocks/rate limits; ask for a proxy list or file path; briefly note format (`http://user:pass@host:port`, one per line). |
| Ambiguous product / wrong URL | Show what failed; ask for a corrected link or a manual price. |
| Commercial/legal constraint | e.g. user must accept paid proxies — state the need and wait. |
| Destructive action | `remove`, bulk disable — confirm if the request was unclear. |

**How to ask**

1. One short sentence: what failed and why it matters.
2. What you need (file, decision, install).
3. Optional: 1–2 concrete recommendations (cheapest path first).
4. What you will do after they answer.

Example:

> Не удалось снять цену с Amazon: сайт отдаёт anti-bot на обычный HTTP.
> Варианты: (1) установить Playwright (`pip install -r requirements-enhanced.txt && playwright install chromium`) и я повторю проверку в браузере; (2) дать прокси в `PRICEWATCH_PROXIES`; (3) записать цену вручную через `set`.
> Что предпочитаете?

Do **not** ask permission for routine HTTP checks, plugin use, or retries when config already exists.

---

## Branch awareness

- **`main`**: stdlib only. No Playwright module. Single proxy via `HTTP(S)_PROXY`.
- **`enhanced`**: Playwright, `pw_proxy`, plugin parsers, this playbook.

If the workspace is on `main` and you need Playwright/plugins, switch to `enhanced` (or tell the user the feature needs that branch).

---

## Adding and managing products

```bash
python3 pricewatch.py add "<url>" [--target 4990] [--name "…"]
python3 pricewatch.py list
python3 pricewatch.py history <id>
python3 pricewatch.py set <id> <price> [--currency RUB]
python3 pricewatch.py watch <id> on|off
python3 pricewatch.py remove <id>
python3 pricewatch.py report
python3 pricewatch.py export --csv /path/out.csv
python3 pricewatch.py status
```

After `add`, if the starting price is missing, apply the same decision tree (retry → Playwright → ask).

---

## Plugin parsers

On `enhanced`, modules under `parsers/` run automatically by host. You do not select them.

If a shop fails markup extraction repeatedly even with a valid HTML page, propose adding `parsers/<shop>.py` (`HOSTS` + `parse`) per `parsers/README.md` — or implement it yourself if the user wants that change in the repo.

---

## Hard limits

- Do not install system packages or browsers without user agreement when install is required.
- Do not invent proxy credentials or scrape free proxy lists into production env without the user opting in.
- Do not parallelize large Playwright batches; checks are sequential by design.
- Do not commit secrets into the repository.
- Do not claim success when `errors` still list the product.

---

## Minimal periodic run

1. Confirm branch (`enhanced` if hard sites are in the list).
2. `check --json` (use proxies/Playwright only as the tree dictates).
3. Notify on alerts; for errors, auto-escalate once, then ask the user only if still stuck.
4. Keep messages short and actionable.

---

## Webhooks

If `PRICEWATCH_WEBHOOK_URL` is set:

- With `PRICEWATCH_WEBHOOK_AUTO=1`, send after checks that produced alerts (and errors if `PRICEWATCH_WEBHOOK_ON_ERRORS=1`).
- Or pass `--webhook` on a specific run.

You may enable auto-webhook when the user already gave a URL and wants messenger/Slack/Discord-style delivery without asking each time. If the URL is missing and delivery was expected, ask for the URL and optional token once, with a one-line why.
