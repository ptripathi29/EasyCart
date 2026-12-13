"""Stage A Batch 2: in-memory rate limiting and trusted-proxy IP resolution.

HTTP limit tests use a stub Starlette app so they never touch MySQL / easycart_db.
Full-app regression tests that need a cart use the test DB via db_session override.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from starlette.applications import Starlette
from starlette.datastructures import Headers
from starlette.responses import PlainTextResponse
from starlette.routing import Route

from app.core.config import Settings
from app.core.rate_limit import (
    CLIENT_IP_HEADER,
    RATE_LIMIT_DETAIL,
    RateLimiter,
    RateLimitMiddleware,
    match_rate_limit_bucket,
    resolve_client_ip,
)
from app.db.session import get_db
from app.main import create_app
from app.services.cart_service import CART_TOKEN_HEADER
from tests.factories import make_product
from tests.test_checkout_api import CHECKOUT_BODY, _add_item, _new_cart

SECRET_URL = (
    "mysql+pymysql://app_user:s3cr3t-p%40ss@127.0.0.1:3306/easycart_db?charset=utf8mb4"
)


def make_settings(**overrides) -> Settings:
    values = {
        "database_url": SECRET_URL,
        "app_env": "test",
        "cors_origins": "http://localhost:4200",
        "allowed_hosts": "testserver,localhost,127.0.0.1",
        "rate_limit_order_lookup_per_minute": 2,
        "rate_limit_cart_create_per_minute": 2,
        "rate_limit_checkout_per_minute": 2,
        "trusted_proxy_ips": "",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


async def _ok(_request):
    return PlainTextResponse("ok")


def _stub_client(settings: Settings) -> TestClient:
    """ASGI app with only RateLimitMiddleware — no database, no TrustedHost."""
    limiter = RateLimiter()
    inner = Starlette(
        routes=[
            Route("/api/v1/orders/{reference}", _ok, methods=["GET"]),
            Route("/api/v1/cart", _ok, methods=["POST"]),
            Route("/api/v1/cart/", _ok, methods=["POST"]),
            Route("/api/v1/checkout", _ok, methods=["POST"]),
            Route("/api/v1/checkout/", _ok, methods=["POST"]),
            Route("/api/v1/products", _ok, methods=["GET"]),
            Route("/api/health", _ok, methods=["GET"]),
        ]
    )
    app = RateLimitMiddleware(inner, settings=settings, limiter=limiter)
    return TestClient(app)


def test_match_rate_limit_bucket_only_protects_target_routes() -> None:
    assert match_rate_limit_bucket("GET", "/api/v1/orders/EC-ABC") == (
        "rate_limit_order_lookup_per_minute"
    )
    assert match_rate_limit_bucket("GET", "/api/v1/orders/EC-ABC/") == (
        "rate_limit_order_lookup_per_minute"
    )
    assert match_rate_limit_bucket("POST", "/api/v1/cart") == (
        "rate_limit_cart_create_per_minute"
    )
    assert match_rate_limit_bucket("POST", "/api/v1/cart/") == (
        "rate_limit_cart_create_per_minute"
    )
    assert match_rate_limit_bucket("POST", "/api/v1/checkout") == (
        "rate_limit_checkout_per_minute"
    )
    assert match_rate_limit_bucket("POST", "/api/v1/checkout/") == (
        "rate_limit_checkout_per_minute"
    )
    assert match_rate_limit_bucket("POST", "/api/v1/cart/items") is None
    assert match_rate_limit_bucket("POST", "/api/v1/cart/items/") is None
    assert match_rate_limit_bucket("GET", "/api/v1/products") is None
    assert match_rate_limit_bucket("GET", "/api/health") is None


def test_trailing_slash_path_variations_share_rate_limit_bucket() -> None:
    client = _stub_client(make_settings(rate_limit_cart_create_per_minute=2))
    assert client.post("/api/v1/cart").status_code == 200
    assert client.post("/api/v1/cart/").status_code == 200
    assert client.post("/api/v1/cart").status_code == 429
    assert client.post("/api/v1/cart/").status_code == 429

    checkout = _stub_client(make_settings(rate_limit_checkout_per_minute=1))
    assert checkout.post("/api/v1/checkout/").status_code == 200
    assert checkout.post("/api/v1/checkout").status_code == 429


def test_untrusted_peer_cannot_spoof_x_real_ip() -> None:
    ip = resolve_client_ip(
        peer="203.0.113.10",
        headers=Headers({CLIENT_IP_HEADER: "198.51.100.1"}),
        trusted_proxy_ips=frozenset(),
    )
    assert ip == "203.0.113.10"


def test_trusted_proxy_uses_x_real_ip() -> None:
    ip = resolve_client_ip(
        peer="10.0.0.2",
        headers=Headers({CLIENT_IP_HEADER: "198.51.100.7"}),
        trusted_proxy_ips=frozenset({"10.0.0.2"}),
    )
    assert ip == "198.51.100.7"


def test_trusted_proxy_ignores_invalid_x_real_ip() -> None:
    ip = resolve_client_ip(
        peer="10.0.0.2",
        headers=Headers({CLIENT_IP_HEADER: "not-an-ip"}),
        trusted_proxy_ips=frozenset({"10.0.0.2"}),
    )
    assert ip == "10.0.0.2"


def test_trusted_proxy_rejects_multi_value_x_real_ip() -> None:
    ip = resolve_client_ip(
        peer="10.0.0.2",
        headers=Headers({CLIENT_IP_HEADER: "198.51.100.1, 203.0.113.9"}),
        trusted_proxy_ips=frozenset({"10.0.0.2"}),
    )
    assert ip == "10.0.0.2"


def test_trusted_proxy_rejects_whitespace_in_x_real_ip() -> None:
    ip = resolve_client_ip(
        peer="10.0.0.2",
        headers=Headers({CLIENT_IP_HEADER: "198.51.100.1 203.0.113.9"}),
        trusted_proxy_ips=frozenset({"10.0.0.2"}),
    )
    assert ip == "10.0.0.2"


def test_x_forwarded_for_is_never_used() -> None:
    ip = resolve_client_ip(
        peer="10.0.0.2",
        headers=Headers(
            {
                "x-forwarded-for": "198.51.100.9",
                CLIENT_IP_HEADER: "198.51.100.9, 10.0.0.2",
            }
        ),
        trusted_proxy_ips=frozenset({"10.0.0.2"}),
    )
    # Multi-value X-Real-IP rejected; X-Forwarded-For ignored → peer.
    assert ip == "10.0.0.2"

    ip_xff_only = resolve_client_ip(
        peer="10.0.0.2",
        headers=Headers({"x-forwarded-for": "198.51.100.9"}),
        trusted_proxy_ips=frozenset({"10.0.0.2"}),
    )
    assert ip_xff_only == "10.0.0.2"


def test_limiter_allows_then_blocks_and_reports_retry_after() -> None:
    limiter = RateLimiter(window_seconds=60.0)
    assert limiter.allow("bucket", "1.2.3.4", 2)[0] is True
    assert limiter.allow("bucket", "1.2.3.4", 2)[0] is True
    allowed, retry_after = limiter.allow("bucket", "1.2.3.4", 2)
    assert allowed is False
    assert retry_after >= 1


def test_limiter_expiry_cleanup_removes_empty_buckets() -> None:
    limiter = RateLimiter(window_seconds=0.05)
    assert limiter.allow("bucket", "1.2.3.4", 5)[0] is True
    time.sleep(0.06)
    assert limiter.allow("other", "1.2.3.4", 5)[0] is True
    with limiter._lock:
        assert ("bucket", "1.2.3.4") not in limiter._hits


def test_limiter_concurrent_requests_cannot_exceed_limit() -> None:
    limiter = RateLimiter(window_seconds=60.0)
    limit = 50
    workers = 20
    attempts = 200

    def hit(_: int) -> bool:
        return limiter.allow("bucket", "203.0.113.50", limit)[0]

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(hit, range(attempts)))

    assert sum(1 for allowed in results if allowed) == limit
    assert sum(1 for allowed in results if not allowed) == attempts - limit


def test_order_lookup_rate_limit_returns_429() -> None:
    client = _stub_client(make_settings(rate_limit_order_lookup_per_minute=2))
    assert client.get("/api/v1/orders/EC-A").status_code == 200
    assert client.get("/api/v1/orders/EC-B").status_code == 200
    blocked = client.get("/api/v1/orders/EC-C")
    assert blocked.status_code == 429
    assert blocked.json() == {"detail": RATE_LIMIT_DETAIL}
    assert int(blocked.headers["Retry-After"]) >= 1


def test_cart_create_rate_limit_isolated_from_order_lookup() -> None:
    client = _stub_client(
        make_settings(
            rate_limit_cart_create_per_minute=2,
            rate_limit_order_lookup_per_minute=100,
        )
    )
    assert client.post("/api/v1/cart").status_code == 200
    assert client.post("/api/v1/cart").status_code == 200
    assert client.post("/api/v1/cart").status_code == 429
    assert client.get("/api/v1/orders/EC-NONE").status_code == 200


def test_checkout_rate_limit_returns_429() -> None:
    client = _stub_client(make_settings(rate_limit_checkout_per_minute=1))
    assert client.post("/api/v1/checkout").status_code == 200
    blocked = client.post("/api/v1/checkout")
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == RATE_LIMIT_DETAIL


def test_catalogue_and_health_are_not_rate_limited() -> None:
    client = _stub_client(make_settings(rate_limit_order_lookup_per_minute=1))
    for _ in range(5):
        assert client.get("/api/v1/products").status_code == 200
        assert client.get("/api/health").status_code == 200


def test_each_create_app_gets_isolated_limiter_state() -> None:
    settings = make_settings(rate_limit_order_lookup_per_minute=1)
    a = _stub_client(settings)
    b = _stub_client(settings)
    assert a.get("/api/v1/orders/EC-A").status_code == 200
    assert a.get("/api/v1/orders/EC-B").status_code == 429
    assert b.get("/api/v1/orders/EC-C").status_code == 200


def test_create_app_still_registers_rate_limiter_on_state() -> None:
    app = create_app(make_settings())
    assert isinstance(app.state.rate_limiter, RateLimiter)


def test_untrusted_spoof_header_does_not_share_limit_bucket() -> None:
    """Two different peers spoofing the same X-Real-IP keep separate counters."""
    settings = make_settings(
        rate_limit_order_lookup_per_minute=1,
        trusted_proxy_ips="",
    )
    limiter = RateLimiter()
    inner = Starlette(routes=[Route("/api/v1/orders/{reference}", _ok, methods=["GET"])])
    app = RateLimitMiddleware(inner, settings=settings, limiter=limiter)

    ip_a = resolve_client_ip(
        peer="203.0.113.1",
        headers=Headers({CLIENT_IP_HEADER: "198.51.100.1"}),
        trusted_proxy_ips=frozenset(),
    )
    ip_b = resolve_client_ip(
        peer="203.0.113.2",
        headers=Headers({CLIENT_IP_HEADER: "198.51.100.1"}),
        trusted_proxy_ips=frozenset(),
    )
    assert ip_a == "203.0.113.1"
    assert ip_b == "203.0.113.2"
    assert limiter.allow("rate_limit_order_lookup_per_minute", ip_a, 1)[0] is True
    assert limiter.allow("rate_limit_order_lookup_per_minute", ip_a, 1)[0] is False
    assert limiter.allow("rate_limit_order_lookup_per_minute", ip_b, 1)[0] is True
    assert app is not None


def test_cors_headers_present_on_429_for_allowed_origin(
    db_session: Session,
) -> None:
    """CORS middleware is outermost, so 429 responses still get ACAO for allowlisted origins."""
    settings = make_settings(rate_limit_order_lookup_per_minute=1)
    app = create_app(settings)
    app.dependency_overrides[get_db] = lambda: db_session
    client = TestClient(app)
    origin = "http://localhost:4200"

    first = client.get("/api/v1/orders/EC-CORSFIRST", headers={"Origin": origin})
    assert first.status_code == 404
    assert first.headers.get("access-control-allow-origin") == origin

    blocked = client.get("/api/v1/orders/EC-CORSSECOND", headers={"Origin": origin})
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == RATE_LIMIT_DETAIL
    assert blocked.headers.get("access-control-allow-origin") == origin
    app.dependency_overrides.clear()


def test_checkout_429_leaves_cart_and_token_intact(db_session: Session) -> None:
    """Rate limit short-circuits before checkout; cart rows and client token remain usable."""
    settings = make_settings(
        rate_limit_checkout_per_minute=1,
        rate_limit_cart_create_per_minute=50,
        rate_limit_order_lookup_per_minute=50,
    )
    app = create_app(settings)
    app.dependency_overrides[get_db] = lambda: db_session
    client = TestClient(app)

    token = _new_cart(client)
    product = make_product(db_session, price=Decimal("25.00"), stock_quantity=5)
    _add_item(client, token, product.id, 1)

    # Consume the single checkout slot without completing a successful checkout.
    burn = client.post("/api/v1/checkout", json={})
    assert burn.status_code == 422

    blocked = client.post(
        "/api/v1/checkout",
        headers={CART_TOKEN_HEADER: token},
        json=CHECKOUT_BODY,
    )
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == RATE_LIMIT_DETAIL

    cart = client.get("/api/v1/cart", headers={CART_TOKEN_HEADER: token})
    assert cart.status_code == 200
    body = cart.json()
    assert body["total_quantity"] == 1
    assert len(body["items"]) == 1
    # Same raw token still authorizes a second cart read after the 429.
    again = client.get("/api/v1/cart", headers={CART_TOKEN_HEADER: token})
    assert again.status_code == 200
    assert again.json()["total_quantity"] == 1

    app.dependency_overrides.clear()
