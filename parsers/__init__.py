"""Plugin price parsers for pricewatch (enhanced branch).

Each module in this package may export:

  HOSTS: list[str]          # substrings matched against URL host
  parse(page, url) -> (price, currency, source) | None

Discovery is automatic: every non-underscore module is loaded once.
Plugins run before the built-in generic parsers (JSON-LD, microdata, …).
"""

from __future__ import annotations

import importlib
import pkgutil
import urllib.parse
from typing import Callable, List, Optional, Tuple

ParseResult = Tuple[float, str, str]
ParseFn = Callable[[str, str], Optional[ParseResult]]

_plugins: Optional[List[tuple]] = None  # list of (name, hosts, parse_fn)


def _discover() -> List[tuple]:
    global _plugins
    if _plugins is not None:
        return _plugins

    found: List[tuple] = []
    package = __name__
    for mod in pkgutil.iter_modules(__path__, package + "."):
        name = mod.name.rsplit(".", 1)[-1]
        if name.startswith("_"):
            continue
        try:
            m = importlib.import_module(mod.name)
        except Exception:
            continue
        hosts = getattr(m, "HOSTS", None) or getattr(m, "HOST", None)
        parse = getattr(m, "parse", None)
        if not parse or not callable(parse):
            continue
        if isinstance(hosts, str):
            hosts = [hosts]
        if not hosts:
            continue
        found.append((name, [h.lower() for h in hosts], parse))

    _plugins = found
    return _plugins


def reload() -> None:
    """Clear cache (tests / dynamic install)."""
    global _plugins
    _plugins = None


def list_plugins() -> List[str]:
    return [name for name, _, _ in _discover()]


def parse_with_plugins(page: str, url: str = "") -> Optional[ParseResult]:
    host = urllib.parse.urlparse(url).netloc.lower() if url else ""
    if host.startswith("www."):
        host = host[4:]

    for name, hosts, parse in _discover():
        if not any(h in host for h in hosts):
            continue
        try:
            res = parse(page, url)
        except Exception:
            res = None
        if res:
            price, currency, source = res
            if source and not source.startswith("plugin:"):
                source = "plugin:%s" % (source if source != name else name)
            return price, currency, source
    return None
