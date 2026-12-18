# Branch strategy

## `main`

Lightweight, **stdlib-only** core.

- No third-party dependencies
- Suitable for AI agents, cron, constrained sandboxes
- Stable CLI and SQLite model
- Domain extractors that stay pure-regex / JSON-LD

Prefer `main` unless you explicitly need the extras below.

## `enhanced`

Experimental and optional features that may add dependencies or complexity.

Candidates for this branch:

- Playwright / Selenium backend (real browser automation outside the sandbox binary)
- Proxy rotation lists and retry/backoff policies
- Per-domain plugin parsers with heavier logic
- Webhooks (Telegram, Discord, generic HTTP)
- Multi-currency conversion helpers
- Optional FastAPI / tiny web UI
- Docker image and compose examples
- More aggressive anti-bot workarounds

Rules of thumb:

1. If a change stays stdlib-only and improves the core path → consider `main`.
2. If it needs `pip install`, long-running browsers, or external services → `enhanced`.
3. Features that mature and can be made optional/stdlib may later be backported to `main`.

## Working on enhanced

```bash
git clone https://github.com/Middle-juice/pricewatch.git
cd pricewatch
git checkout enhanced
```

Keep the public CLI of the core script compatible where possible, so switching branches does not break agent scripts.
