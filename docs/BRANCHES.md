# Branch strategy

## `main`

Lightweight, **stdlib-only** core.

- No third-party dependencies
- Suitable for AI agents, cron, constrained sandboxes
- Stable CLI and SQLite model

Prefer `main` unless you explicitly need the extras below.

## `enhanced`

Optional features (some still stdlib, some need pip).

Already on this branch:

- **Playwright** backend — real Chromium (`docs/ENHANCED.md`)
- **Proxy rotation + retries** — stdlib (`pw_proxy.py`)
- **Plugin parsers** — modular domain extractors (`parsers/`)
- **Agent instructions** — `docs/AGENT.md`

Still candidates:

- Webhooks (Telegram, Discord, HTTP)
- Docker image / compose
- Optional tiny web UI

```bash
git clone https://github.com/Middle-juice/pricewatch.git
cd pricewatch
git checkout enhanced
```
