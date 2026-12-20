"""Proxy rotation and retry helpers for pricewatch (enhanced branch).

Still stdlib-only. No extra packages required.

Configuration (any of):

  PRICEWATCH_PROXIES=http://user:pass@host1:8080,http://host2:3128
  PRICEWATCH_PROXY_FILE=/path/to/proxies.txt   # one proxy URL per line
  HTTPS_PROXY / HTTP_PROXY                     # single proxy (existing behaviour)

  PRICEWATCH_RETRIES=3                         # attempts per request (default 3)
  PRICEWATCH_RETRY_DELAY=1.5                   # base delay seconds (default 1.5)
  PRICEWATCH_RETRY_BACKOFF=2.0                 # multiplier (default 2.0)

Proxy list is rotated round-robin across successful and failed attempts.
"""

from __future__ import annotations

import os
import random
import time
import urllib.error
import urllib.request
from typing import Callable, List, Optional, TypeVar

T = TypeVar("T")

_proxy_list: Optional[List[str]] = None
_proxy_index: int = 0


def _load_proxies() -> List[str]:
    global _proxy_list
    if _proxy_list is not None:
        return _proxy_list

    proxies: List[str] = []

    env_list = os.environ.get("PRICEWATCH_PROXIES", "").strip()
    if env_list:
        for part in env_list.split(","):
            p = part.strip()
            if p:
                proxies.append(p)

    path = os.environ.get("PRICEWATCH_PROXY_FILE", "").strip()
    if path and os.path.isfile(path):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#"):
                    proxies.append(line)

    # Single classic env proxy as last resort entry
    single = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY")
    if single and single not in proxies:
        proxies.append(single.strip())

    _proxy_list = proxies
    return _proxy_list


def reset_proxy_list() -> None:
    """Force reload on next call (useful in tests)."""
    global _proxy_list, _proxy_index
    _proxy_list = None
    _proxy_index = 0


def next_proxy() -> Optional[str]:
    """Round-robin next proxy URL, or None if list is empty."""
    global _proxy_index
    proxies = _load_proxies()
    if not proxies:
        return None
    proxy = proxies[_proxy_index % len(proxies)]
    _proxy_index += 1
    return proxy


def proxy_count() -> int:
    return len(_load_proxies())


def retry_settings():
    retries = int(os.environ.get("PRICEWATCH_RETRIES", "3") or "3")
    delay = float(os.environ.get("PRICEWATCH_RETRY_DELAY", "1.5") or "1.5")
    backoff = float(os.environ.get("PRICEWATCH_RETRY_BACKOFF", "2.0") or "2.0")
    retries = max(1, min(retries, 10))
    delay = max(0.0, min(delay, 60.0))
    backoff = max(1.0, min(backoff, 5.0))
    return retries, delay, backoff


def with_retries(fn: Callable[[Optional[str]], T], *, label: str = "request") -> T:
    """Call fn(proxy) up to N times, rotating proxy and sleeping with backoff.

    fn receives the proxy URL (or None) and must either return a value or raise.
    The last exception is re-raised if all attempts fail.
    """
    retries, delay, backoff = retry_settings()
    last_exc: Optional[BaseException] = None
    wait = delay

    for attempt in range(1, retries + 1):
        proxy = next_proxy()
        try:
            return fn(proxy)
        except Exception as exc:  # noqa: BLE001 — intentional broad catch for retry
            last_exc = exc
            if attempt >= retries:
                break
            # small jitter so parallel runs don't sync
            jitter = random.uniform(0, wait * 0.2)
            time.sleep(wait + jitter)
            wait *= backoff

    assert last_exc is not None
    raise last_exc


def build_opener(proxy: Optional[str] = None):
    """urllib opener that optionally uses an HTTP/HTTPS proxy."""
    if not proxy:
        return urllib.request.build_opener()
    handler = urllib.request.ProxyHandler({"http": proxy, "https": proxy})
    return urllib.request.build_opener(handler)
