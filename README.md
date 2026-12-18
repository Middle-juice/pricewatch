# pricewatch

Lightweight price tracker for online stores and marketplaces.  
Python 3.8+, **stdlib only** (no pip install required). Stores full price history in SQLite, checks prices on a schedule, and reports drops or target-price hits.

Designed to be driven by an AI agent or cron. Perfect for personal monitoring of Wildberries, many regular shops, and (with limitations) other platforms.

**Русская версия:** [README.ru.md](README.ru.md)

## Features

- SQLite history (`data/prices.db`) with min/max and change vs previous check
- Price extraction:
  - **Wildberries** — public JSON API (`card.wb.ru`)
  - Most HTML shops — JSON-LD (`schema.org/Product`), microdata, Open Graph / product meta tags, title patterns (“купить за 559 ₽”)
  - Blocked sites — optional real browser fallback (sandbox `genteam-browser` or your own)
- Alerts on price drop (default threshold 0.5 %) and when target price is reached
- Ready-to-send chat message (`check --chat`) and machine-readable JSON (`check --json`)
- CSV export of full history
- Manual price entry when automatic check is impossible

## Quick start

```bash
git clone https://github.com/Middle-juice/pricewatch.git
cd pricewatch

python3 pricewatch.py add "https://www.wildberries.ru/catalog/1560826374/detail.aspx" --target 4990
python3 pricewatch.py list
python3 pricewatch.py check
python3 pricewatch.py check --chat          # human-readable alerts only
python3 pricewatch.py check --json          # for agents / scripts
```

Run the offline parser tests:

```bash
python3 tests/test_parse.py
```

## Commands

| Command | Description |
|---------|-------------|
| `add <url> [--name "..."] [--target 4990]` | Add a product |
| `list` | List products, current price, min |
| `check [--id N] [--json] [--chat] [--browser auto\|never\|always] [--min-drop 0.5]` | Check prices |
| `history <id>` | Full price history |
| `set <id> <price> [--source manual]` | Record price manually |
| `watch <id> on\|off` | Pause / resume monitoring |
| `rename <id> "New name"` | Rename product |
| `remove <id>` | Delete product and its history |
| `report` | Short summary |
| `export [--csv path]` | Export history to CSV |
| `status` | How many products and last check time |

## How price checking works

1. **Wildberries** — public API (`card.wb.ru`). Usually the most reliable path.
2. **Ordinary HTML shops** — parse structured data (JSON-LD, microdata, meta tags) and common title patterns.
3. **Sites that block server IPs** — optional browser (`PRICEWATCH_BROWSER`, default `genteam-browser`). Opens the page and extracts price from title or visible text.

### Marketplace support reality

| Platform | Automatic check | Notes |
|----------|-----------------|-------|
| Wildberries | Excellent | Via public API |
| Many independent shops | Good | Depends on schema.org / meta tags |
| Etsy | Good–Partial | Dedicated lightweight patterns + JSON-LD |
| AliExpress | Partial | Dedicated patterns; anti-bot often requires proxy/browser |
| eBay | Partial | Dedicated patterns; auctions vs Buy-It-Now |
| Amazon | Poor | Strong anti-bot; best-effort patterns only |
| Avito | Poor | Similar to Ozon — region/anti-bot blocks |
| Ozon, Yandex Market | Poor / unsupported | Strong anti-bot + region blocks. Use `set` or WB |
| Lamoda, DNS, M.Video, Citilink, Megamarket | Partial | HTML parsing; may need browser |

**You can add any URL.** The tool will try HTTP → structured data → browser. Success depends on the site’s anti-bot measures, not on a hard-coded allow-list.

## Region / anti-bot blocks — what actually works

Simple header tricks are rarely enough against modern marketplaces.

Practical options (from easiest to more involved):

1. **HTTP(S) proxy / residential proxy**  
   Standard environment variables work with `urllib`:
   ```bash
   export HTTPS_PROXY=http://user:pass@proxy:port
   export HTTP_PROXY=http://user:pass@proxy:port
   ```
   Residential or mobile proxies from the target country give the best success rate.

2. **Browser fallback**  
   Set `PRICEWATCH_BROWSER` to a real browser automation binary that can return page title / text snapshot. In restricted sandboxes this is often already provided.

3. **Manual entry**  
   `set <id> <price> --source manual` — always available and keeps history consistent.

4. **Same product on a friendlier platform**  
   Prefer Wildberries links when the same SKU exists there.

There is no reliable “simple free bypass” for Ozon / Yandex Market from a datacenter IP. Expect to use proxies + browser or manual updates.

## Environment variables

| Variable | Default | Meaning |
|----------|---------|---------|
| `PRICEWATCH_DB` | `./data/prices.db` | SQLite database path |
| `PRICEWATCH_BROWSER` | `genteam-browser` | Browser binary for fallback |
| `PRICEWATCH_NO_BROWSER` | — | Set to `1` to disable browser completely |
| `PRICEWATCH_UNSUPPORTED` | `Ozon,Яндекс Маркет` | Comma-separated marketplaces treated as unsupported |
| `HTTP_PROXY` / `HTTPS_PROXY` | — | Proxy for all HTTP requests |

## Scheduling (example)

The tool itself does not run as a daemon. Use cron, systemd timer, or your agent platform:

```cron
# Twice a day (Moscow time example)
0 7,16 * * * cd /path/to/pricewatch && python3 pricewatch.py check --json >> /tmp/pw.log 2>&1
```

Typical agent flow:

1. `check --json`
2. If `alerts` is non-empty → send the chat-ready text
3. On errors → one short status line
4. Silence when nothing changed

## Limitations

- Price is a snapshot at check time. Multiple price changes during the day will only show the value at the moment of the run.
- Browser path depends on the environment; outside a prepared sandbox you need to supply your own automation.
- Some sites return different prices by region / logged-in state; the tool sees the public/server view.

## Possible improvements (roadmap ideas)

- Built-in proxy rotation and simple retry/backoff
- Pluggable parsers per domain
- Optional Playwright / Selenium backend
- Webhook / Telegram / Discord notifications
- Multi-currency normalization and “price per unit”
- Tiny optional web UI or FastAPI endpoint
- Docker image for easy self-hosting

Contributions that stay stdlib-friendly (or clearly optional) are welcome.

## License

**PolyForm Noncommercial License 1.0.0**

- Free for personal, research, educational, and other non-commercial use.
- Commercial use requires a separate paid license — contact the repository owner.

See [LICENSE](LICENSE) for the full text.

## Credits

Originally written as a small agent-friendly utility. Public release and documentation prepared for the community.
