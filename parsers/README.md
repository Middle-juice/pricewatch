# Plugin parsers

Drop-in modules that extract a price from product HTML for a specific host.

## Contract

Each module must define:

```python
HOSTS = ["example.com", "shop.example.com"]  # matched as substrings of the URL host

def parse(page: str, url: str = ""):
    """Return (price: float, currency: str, source: str) or None."""
    ...
```

## Adding a shop

1. Create `parsers/myshop.py` with `HOSTS` and `parse`.
2. No registration step — modules are auto-discovered on import.
3. Keep the plugin pure (no network). Fetching stays in `pricewatch.py`.

## Order

`parse_page_html` tries:

1. Plugins in this package
2. Built-in `parse_domain_specific` (legacy)
3. JSON-LD / microdata / meta / title

## Tests

Offline fixtures can call `parse(html, url)` directly without the full CLI.
