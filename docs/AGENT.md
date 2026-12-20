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

- `alerts` → notify the user (chat, Telegram, webhook as configured).
- `errors` → classify (see decision tree); retry with a stronger backend if appropriate; only then escalate.
- empty alerts + empty errors → nothing to say (or a one-line “all quiet” if the user expects a heartbeat).

Use `check --chat` when the channel is a messenger and you only need the human-readable block.

---

## Choosing a fetch backend (autonomous)

Try in this order. Escalate only after failure.

| Step | When | How |
|------|------|-----|
| 1. HTTP + plugins | Always first | default `check` / `add` |
| 2. Retry with proxies | HTTP failed with block / timeout / region error **and** proxies are already configured | same command; `pw_proxy` rotates automatically |
| 3. Playwright | After step 1–2 still fail, **or** marketplace is known JS-heavy (Amazon, AliExpress, Avito, similar) and last error was anti-bot / empty markup | `check --browser playwright` |
| 4. Manual / user | Price still unknown, or required resource missing | ask the user |

**Wildberries:** prefer `source: wb-api`. Do not open Playwright for WB unless the API path repeatedly fails.

**Ozon / Yandex Market:** after one failed HTTP attempt, try Playwright if available; otherwise explain the limit and offer `set` or a Wildberries mirror URL.

Prefer per-run `--browser playwright` over permanently setting `PRICEWATCH_USE_PLAYWRIGHT=1`.

---

## Proxies (autonomous use)

If `PRICEWATCH_PROXIES`, `PRICEWATCH_PROXY_FILE`, or `HTTP(S)_PROXY` is already set — use them.

```bash
export PRICEWATCH_RETRIES=3
export PRICEWATCH_RETRY_DELAY=1.5
export PRICEWATCH_RETRY_BACKOFF=2.0
export PRICEWATCH_DELAY=1
```

You may set these for the process if not already set and checks are failing due to rate limits.

---

## Decision tree after a failed product check

```
error type?
│
├─ transient network / timeout
│     → built-in retries; if still failing, escalate later or ask
│
├─ anti-bot / captcha / access denied / empty page
│     → proxies already rotated if configured
│     → if Playwright available: retry with --browser playwright
│     → else: ask user (proxies and/or Playwright install) OR offer manual set
│
├─ Ozon / Яндекс Маркет without working browser path
│     → explain briefly; offer manual set, WB mirror, or Playwright
│
└─ price not found in markup (page loaded)
      → try Playwright once if available
      → else ask user for a price snapshot or a better URL
```

Never invent prices.

---

## When to ask the user

Ask only if you cannot proceed usefully without them.

| Situation | How to ask |
|-----------|------------|
| Playwright needed but not installed | Explain anti-bot; give install commands; offer alternatives |
| Proxies would help but none configured | Explain blocks; ask for list/file; show format |
| Telegram expected but token/chat missing | Ask for bot token + chat_id; short BotFather / getUpdates tip |
| Ambiguous URL / product | Show failure; ask for corrected link or manual price |
| Destructive action unclear | Confirm before `remove` / bulk disable |

**How to ask:** (1) what failed and why, (2) what you need, (3) 1–2 options, (4) what you will do next.

Do **not** ask permission for routine HTTP checks, plugins, or retries when config already exists.

---

## Telegram

If `PRICEWATCH_TELEGRAM_BOT_TOKEN` and `PRICEWATCH_TELEGRAM_CHAT_ID` are set:

- With `PRICEWATCH_TELEGRAM_AUTO=1`, send after checks that produced alerts (and errors if `PRICEWATCH_TELEGRAM_ON_ERRORS=1`).
- Or pass `--telegram` on a specific run.

You may enable auto-Telegram once the user provided token and chat_id. If delivery is expected but credentials are missing, ask once for bot token + chat_id, with a short how-to (BotFather, getUpdates).

---

## Webhooks

If `PRICEWATCH_WEBHOOK_URL` is set: `--webhook` or `PRICEWATCH_WEBHOOK_AUTO=1`. Same autonomy rules as Telegram.

---

## Branch awareness

- **`main`**: stdlib only.
- **`enhanced`**: Playwright, proxies, plugins, webhooks, Telegram, this playbook.

---

## Commands

```bash
python3 pricewatch.py add "<url>" [--target 4990] [--name "…"]
python3 pricewatch.py list
python3 pricewatch.py check [--json] [--chat] [--telegram] [--webhook] [--browser playwright]
python3 pricewatch.py history <id>
python3 pricewatch.py set <id> <price> [--currency RUB]
python3 pricewatch.py watch <id> on|off
python3 pricewatch.py remove <id>
python3 pricewatch.py report
python3 pricewatch.py export --csv /path/out.csv
python3 pricewatch.py status
```

---

## Plugin parsers

On `enhanced`, `parsers/` modules run automatically by host. If a shop fails markup extraction repeatedly, propose or implement `parsers/<shop>.py`.

---

## Hard limits

- Do not install browsers/packages without user agreement when install is required.
- Do not invent proxy credentials.
- Do not parallelize large Playwright batches.
- Do not commit secrets.
- Do not claim success when `errors` still list the product.

---

## Minimal periodic run

1. Branch `enhanced` if hard sites are tracked.
2. `check --json` (escalate backends as the tree dictates).
3. Notify on alerts (Telegram/webhook if configured).
4. Auto-escalate errors once; ask the user only if still stuck.
