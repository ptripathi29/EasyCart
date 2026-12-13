"""In-memory, route-scoped rate limiting for EasyCart (no extra dependencies).

Client IP resolution:
- Default: ``request.client.host`` (immediate peer).
- Forwarded header (``X-Real-IP`` only) is honored **only** when the peer is listed in
  ``TRUSTED_PROXY_IPS``. The reverse proxy must *overwrite* ``X-Real-IP`` with the
  original client address — never append untrusted values. ``X-Forwarded-For`` is
  intentionally ignored to avoid spoofable multi-hop chains in Stage A.
"""

from __future__ import annotations

import ipaddress
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable
from typing import Any

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

RATE_LIMIT_DETAIL = "Rate limit exceeded. Try again shortly."
CLIENT_IP_HEADER = "x-real-ip"

# (method, path_matcher) → settings attribute for limit
# path_matcher: exact string or prefix with trailing marker
_PROTECTED: tuple[tuple[str, str, str], ...] = (
    ("GET", "prefix:/api/v1/orders/", "rate_limit_order_lookup_per_minute"),
    ("POST", "exact:/api/v1/cart", "rate_limit_cart_create_per_minute"),
    ("POST", "exact:/api/v1/checkout", "rate_limit_checkout_per_minute"),
)


def _parse_ip_list(raw: str) -> frozenset[str]:
    return frozenset(part.strip() for part in raw.split(",") if part.strip())


def _strip_trailing_slashes(path: str) -> str:
    """Normalize trailing slashes for exact route matching (keep ``/`` as-is)."""
    if path == "/" or not path:
        return path
    return path.rstrip("/")


def resolve_client_ip(
    *,
    peer: str | None,
    headers: Headers,
    trusted_proxy_ips: frozenset[str],
) -> str:
    """Return the rate-limit key IP.

    Untrusted peers cannot override identity via ``X-Real-IP``.
    Trusted peers may supply a single IPv4/IPv6 literal in ``X-Real-IP`` only;
    multi-value or malformed values are rejected (peer IP is used instead).
    ``X-Forwarded-For`` is never consulted.
    """
    peer_ip = (peer or "").strip() or "unknown"
    if peer_ip not in trusted_proxy_ips:
        return peer_ip

    forwarded = headers.get(CLIENT_IP_HEADER)
    if not forwarded:
        return peer_ip
    candidate = forwarded.strip()
    # Reject multi-value / appended chains (proxy must overwrite, not append).
    if not candidate or "," in candidate or any(ch.isspace() for ch in candidate):
        return peer_ip
    try:
        # Reject empty / nonsense; accept IPv4/IPv6 literals only.
        ipaddress.ip_address(candidate)
    except ValueError:
        return peer_ip
    return candidate


class RateLimiter:
    """Fixed one-minute window counters keyed by ``(bucket, client_ip)``."""

    def __init__(self, *, window_seconds: float = 60.0) -> None:
        self._window = window_seconds
        self._lock = threading.Lock()
        self._hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def allow(self, bucket: str, client_ip: str, limit: int) -> tuple[bool, int]:
        """Return ``(allowed, retry_after_seconds)``."""
        # Settings validation requires limit >= 1; fail closed if misconfigured.
        if limit <= 0:
            return False, 1

        now = time.monotonic()
        key = (bucket, client_ip)
        with self._lock:
            self._purge_unlocked(now)
            stamps = self._hits[key]
            cutoff = now - self._window
            while stamps and stamps[0] <= cutoff:
                stamps.popleft()

            if len(stamps) >= limit:
                retry_after = max(1, int(self._window - (now - stamps[0])) + 1)
                return False, retry_after

            stamps.append(now)
            return True, 0

    def _purge_unlocked(self, now: float) -> None:
        """Drop empty/expired buckets to bound memory."""
        cutoff = now - self._window
        empty_keys: list[tuple[str, str]] = []
        for key, stamps in self._hits.items():
            while stamps and stamps[0] <= cutoff:
                stamps.popleft()
            if not stamps:
                empty_keys.append(key)
        for key in empty_keys:
            del self._hits[key]


def match_rate_limit_bucket(method: str, path: str) -> str | None:
    """Match protected routes; exact paths ignore a trailing slash."""
    for m, matcher, bucket in _PROTECTED:
        if method.upper() != m:
            continue
        if matcher.startswith("exact:"):
            target = matcher[6:]
            if _strip_trailing_slashes(path) == target:
                return bucket
        elif matcher.startswith("prefix:"):
            if path.startswith(matcher[7:]):
                return bucket
    return None


class RateLimitMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        *,
        settings: Any,
        limiter: RateLimiter,
        limit_getter: Callable[[Any, str], int] | None = None,
    ) -> None:
        self.app = app
        self.settings = settings
        self.limiter = limiter
        self._limit_getter = limit_getter or _default_limit_getter
        self._trusted = _parse_ip_list(getattr(settings, "trusted_proxy_ips", "") or "")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "GET")
        path = scope.get("path", "")
        bucket = match_rate_limit_bucket(method, path)
        if bucket is None:
            await self.app(scope, receive, send)
            return

        client = scope.get("client")
        peer = client[0] if client else None
        headers = Headers(scope=scope)
        client_ip = resolve_client_ip(
            peer=peer,
            headers=headers,
            trusted_proxy_ips=self._trusted,
        )
        limit = self._limit_getter(self.settings, bucket)
        allowed, retry_after = self.limiter.allow(bucket, client_ip, limit)
        if not allowed:
            response = JSONResponse(
                status_code=429,
                content={"detail": RATE_LIMIT_DETAIL},
                headers={"Retry-After": str(retry_after)},
            )
            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)


def _default_limit_getter(settings: Any, bucket: str) -> int:
    return int(getattr(settings, bucket))
