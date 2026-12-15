# Security review

This is a code review of controls that are present in the EasyCart repository. It is not a penetration test and not an external audit. No secret values belong in this document.

## Verified controls

**Environment validation.** `backend/app/core/config.py` loads `DATABASE_URL` as a secret string and accepts only URLs that start with `mysql+pymysql://`. For every `APP_ENV` other than `development` and `test`, startup fails unless `CORS_ORIGINS` and `ALLOWED_HOSTS` are non-empty and contain no `*`. `backend/scripts/start.sh` is not used; the Railway `start.sh` at the repository root repeats those checks and refuses `development` and `test` before it migrates or starts Uvicorn. It does not print the variable values.

**CORS and allowed hosts.** `backend/app/main.py` installs `TrustedHostMiddleware` and `CORSMiddleware`. Allowed methods are `GET`, `POST`, `PATCH`, and `DELETE`. Allowed request headers are `Content-Type` and `X-Cart-Token`. OpenAPI docs are enabled only when `APP_ENV` is `development` or `test`.

**Rate limiting.** `backend/app/core/rate_limit.py` limits, per client IP and rolling minute:

- `POST /api/v1/cart` (default 20)
- `POST /api/v1/checkout` (default 10)
- `GET /api/v1/orders/*` (default 30)

Other cart modification endpoints, catalogue endpoints, and health endpoints are not rate-limited. The limiter trusts `X-Real-IP` only when the immediate peer is listed in `TRUSTED_PROXY_IPS`. It ignores `X-Forwarded-For`. Counters are stored in memory in that process.

**Cart tokens.** `backend/app/core/security.py` creates the guest token with `secrets.token_urlsafe` and stores only the SHA-256 hex digest in `carts.token_hash`. Order references use `secrets.token_hex(5)` and are not sequential database ids. Checkout does not accept prices from the client.

**Public order lookup.** `PublicOrderResponse` in `backend/app/schemas/order.py` returns reference, status, totals, and line items. It omits customer and shipping fields. The checkout response model still includes those fields for the shopper who just placed the order.

**Test database isolation.** `backend/tests/conftest.py` refuses to run if `TEST_DATABASE_URL` is missing, if its database name does not contain `test`, or if that name equals the `DATABASE_URL` database. Playwright's `backend/scripts/e2e_db.py` and `backend/scripts/run_e2e_api.py` go further: they accept only the database name `easycart_test_db`, and they exit if that name is the same as the development database. The E2E seed deletes catalogue rows only after a live `SELECT DATABASE()` check. `scripts/seed_dev_db.py` writes only to `easycart_db` and refuses the test database.

**Deploy context.** `.dockerignore` excludes `.env` files, including `backend/.env` via `**/.env`, plus virtual environments and local build and test output. The Dockerfile copies application source, requirements, migrations, and both `scripts/seed_dev_db.py` and `scripts/seed_production_catalogue.py`. It does not copy `.env` or the E2E scripts that wipe rows. The development seeder refuses every database name except `easycart_db` and must never be used against production.

## Webhook signatures

There is no webhook endpoint and no signature check in the backend. EasyCart does not receive payment or shipping webhooks. A signature control was not verified because that feature is not in the code.

## Limitations and remaining review

- This review did not send attack traffic, review a running production host, or hire an external auditor.
- The operator successfully ran the production catalogue seeder. This review did not independently verify the live Railway host, TLS configuration, or production allowlists.
- The rate limiter does not span multiple API processes. If `TRUSTED_PROXY_IPS` is empty behind Caddy, every visitor can share one proxy IP and one small checkout limit. Adding, updating, and removing cart items is outside the three limited routes above.
- Guest checkout has no customer accounts. Anyone who learns an order reference can request the public order payload. The raw cart token in the browser is in `localStorage`, not an HttpOnly cookie, even though the hash comment mentions a cookie as the preferred holder.
- Order references are `EC-` plus 10 hex characters from `secrets.token_hex(5)`, about 40 bits of randomness. Public lookup requires no account. The lookup route is limited to 30 requests per minute per IP, and references may still be guessed online. That is a residual risk. This review did not confirm a successful guess.
- Checkout still returns customer and shipping details to the browser that submitted them. Only the later public lookup hides them.
- `scripts/seed_production_catalogue.py` is the production catalogue loader. It requires `--confirm-production` and `APP_ENV=production`, checks the connected database name, and inserts only missing categories and products. It does not delete or overwrite existing rows. The operator ran it successfully. `scripts/seed_dev_db.py` must not be used on that database.
- Pytest's guard allows any database name that contains `test` and differs from development. The Playwright scripts are stricter and require the exact name `easycart_test_db`.
