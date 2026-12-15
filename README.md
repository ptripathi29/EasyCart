# EasyCart

A small e-commerce application built for a technical assignment.

- **Frontend:** Angular (latest stable, standalone components and signals), in `frontend/`
- **Backend:** Python FastAPI + SQLAlchemy 2.x + PyMySQL, with Alembic migrations, in `backend/`
- **Database:** MySQL 8.4 (`easycart_db` for development, `easycart_test_db` for automated tests)
- **Tests:** pytest (backend), Angular unit tests with Vitest (frontend), and Playwright browser E2E in `frontend/e2e/`.

> **Status:** Guest storefront plus REST APIs for catalogue, cart, simulated checkout, and public order lookup. There are **no customer accounts**, **no confirmation emails**, and **no payment gateway**. Checkout confirms the order immediately after a successful `POST /api/v1/checkout`.

> **Current routes:** `frontend/src/app/app.routes.ts` registers `/` (home), `/products`, `/products/:slug`, `/cart`, `/checkout`, and `/orders/:reference`. Unknown paths show a not-found page. The checkout and order HTTP clients live in `frontend/src/app/core/api/`.

> Technology note: the assignment's restriction list names Python, while its requirements also call for pytest. Python/FastAPI is used on the project owner's decision. See "Decisions" below.

## Repository layout

```
EasyCart/
  README.md
  docs/AI_DEVELOPMENT_LOG.md
  docs/SECURITY_REVIEW.md
  Dockerfile                   Railway image: Angular build, FastAPI, Caddy
  Caddyfile                    public proxy: site + /api
  start.sh                     migrate, then Uvicorn and Caddy
  .dockerignore
  .gitignore
  frontend/                    Angular app (http://localhost:4200)
    proxy.conf.js              dev proxy: /api -> backend
    .env.example               API_PROXY_TARGET
    src/app/
      core/api/                HTTP clients (health, categories, products, cart,
                               checkout, orders)
      features/                home, catalog, cart, checkout, orders pages
  backend/                     FastAPI app (http://127.0.0.1:8000)
    .env.example               DATABASE_URL, TEST_DATABASE_URL, APP_ENV, CORS, hosts,
                               rate limits, TRUSTED_PROXY_IPS
    alembic.ini                Alembic config (no database URL stored here)
    migrations/                Alembic environment and versions/ (0001–0004)
    pyproject.toml             pytest and ruff configuration
    requirements.txt           runtime dependencies (pinned)
    requirements-dev.txt       test and lint dependencies (pinned)
    scripts/seed_dev_db.py     optional catalogue seed for easycart_db only
    scripts/seed_production_catalogue.py
                               production catalogue seed; missing rows only
    app/
      main.py                  app factory, CORS, TrustedHost, rate-limit middleware
      api/                     routes (HTTP only) and dependency wiring
      schemas/                 Pydantic request/response models
      services/                business logic
      repositories/            database access (queries)
      models/                  SQLAlchemy ORM (Category, Product, Cart, Order, …)
      db/                      engine + pooling, sessions, declarative base
      core/                    settings, cart-token helpers, rate limiting
    tests/                     pytest suite (runs against easycart_test_db)
```

Layering on the backend: `api (routes)` -> `services` -> `repositories` -> `db`. Routes never touch the database directly. Catalog, cart, checkout, and orders live under `/api/v1`; health stays at `/api/health`. Configuration (`core/config.py`), engine and sessions (`db/session.py`) and models (`models/`) are kept in separate modules.

## Prerequisites (Windows)

| Tool | Version | Check |
| --- | --- | --- |
| Node.js | 24.15 or newer (or 22.22.3+ / 26+) | `node -v` |
| npm | bundled with Node | `npm -v` |
| Python | 3.11 or newer (developed on 3.14) | `py --version` |
| MySQL Server | 8.4 (running as a Windows service, port 3306) | `Get-Service MySQL*` |
| Git | any recent version | `git --version` |

Use **PowerShell**. On Windows, use `py` rather than `python` (see Troubleshooting). Docker is not needed.

## 1. MySQL: create the databases (once)

Create two empty databases, one for development and one for automated tests. Use the MySQL command line client or MySQL Workbench with an account that may create databases (for example `root`):

```sql
CREATE DATABASE IF NOT EXISTS easycart_db      CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE DATABASE IF NOT EXISTS easycart_test_db CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
```

Optionally create a dedicated application user instead of using `root` (choose your own password; never commit it):

```sql
CREATE USER 'easycart'@'localhost' IDENTIFIED BY '<choose-a-strong-password>';
GRANT ALL PRIVILEGES ON easycart_db.*      TO 'easycart'@'localhost';
GRANT ALL PRIVILEGES ON easycart_test_db.* TO 'easycart'@'localhost';
```

The app never needs `root`. Tests only ever touch `easycart_test_db`.

## 2. Backend: first-time setup

```powershell
cd backend

# Create and activate a virtual environment
py -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies (includes the SQLAlchemy Windows workaround, see below)
$env:DISABLE_SQLALCHEMY_CEXT = "1"
pip install --no-binary SQLAlchemy -r requirements-dev.txt

# Create your local environment file (git-ignored), then edit it
copy .env.example .env
notepad .env
```

In `backend\.env`, replace `YOUR_MYSQL_USER` and `YOUR_MYSQL_PASSWORD` in both `DATABASE_URL` (database `easycart_db`) and `TEST_DATABASE_URL` (database `easycart_test_db`). If the password contains special characters such as `@ : / # % ?`, URL-encode them (for example `@` becomes `%40`). `.env` is git-ignored, and the application never prints credentials (database URLs are held as secrets and the password is masked in logs).

Copy `backend/.env.example` for the full list of variables: `APP_ENV`, pool settings, `CORS_ORIGINS`, `ALLOWED_HOSTS`, rate limits, and `TRUSTED_PROXY_IPS`. Defaults in the example file are safe for local `development`.

If `Activate.ps1` is blocked by PowerShell's execution policy, run once:
`Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`.
Or skip activation and call the venv directly, for example `.\.venv\Scripts\python.exe -m pytest`.

### SQLAlchemy Windows workaround (required on the original dev machine)

On this project's development machine, Windows **Application Control** blocked SQLAlchemy's optional compiled speed-up files (`*.pyd`). The symptom is:

```
ImportError: DLL load failed while importing _immutabledict_cy:
An Application Control policy has blocked this file.
```

The fix is to install SQLAlchemy as pure Python (slightly slower, fully functional). The install command above already does this. If you installed normally first and hit the error, repair it with:

```powershell
$env:DISABLE_SQLALCHEMY_CEXT = "1"
pip install --force-reinstall --no-deps --no-binary SQLAlchemy "SQLAlchemy==2.1.10"
```

You can confirm it worked with `python -c "import sqlalchemy; print(sqlalchemy.__version__)"` and by checking that no `.pyd` files exist under `.venv\Lib\site-packages\sqlalchemy`. Machines without this policy can use a plain `pip install -r requirements-dev.txt`.

## 3. Backend: apply database migrations

Schema changes are managed by Alembic (the app does not create tables itself). Run from `backend` with the virtual environment active:

```powershell
python -m alembic upgrade head        # apply all migrations to easycart_db
python -m alembic current             # show the current revision
python -m alembic history             # list migrations
python -m alembic revision --autogenerate -m "describe the change"
```

Always run Alembic from inside `backend\` (its config resolves the `app` package relative to the current folder). `python -m alembic ...` is used instead of the `alembic` command because Windows Application Control can block the generated `.exe` launchers in `.venv\Scripts` (see Troubleshooting).

The database URL comes from `DATABASE_URL` in `backend\.env`; it is not stored in `alembic.ini`. The tests apply migrations to `easycart_test_db` automatically.

> Never run `alembic downgrade` or reset against `easycart_db`. Migration up/down tests run only on `easycart_test_db`, through a guarded fixture that refuses any other database.

### Development catalogue seed (optional)

After migrations, populate **`easycart_db` only** with sample categories and products for local browsing. The seeder is idempotent (safe to re-run): it inserts missing rows by slug and never deletes, truncates, or drops tables. It refuses to run against `easycart_test_db` or any other database.

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python scripts\seed_dev_db.py
```

Expected result: 5 categories (Electronics, Fashion, Home & Kitchen, Beauty, Accessories) and 20 products with INR prices and public image URLs. Re-running prints skipped counts instead of creating duplicates.

`scripts/seed_dev_db.py` is for the local development database only. It refuses every database name except `easycart_db`. Do not point it at a production or Railway database. Production catalogue loading is `scripts/seed_production_catalogue.py`. It requires `--confirm-production` and `APP_ENV=production`, verifies the connected database name, and inserts only missing categories and products. It does not delete or overwrite existing rows. `start.sh` does not run it.

Playwright helpers under `backend/scripts/e2e_db.py` target `easycart_test_db` only and wipe that test catalogue. Do not use them for local UI work or production.

### Database design

| Revision | Creates |
| --- | --- |
| `0001` | Baseline (`alembic_version` only; no shopping tables) |
| `0002` | `categories`, `products` |
| `0003` | `carts`, `cart_items` |
| `0004` | `orders`, `order_items` |

- **Relationships:** `categories 1-N products`; `carts 1-N cart_items N-1 products`; `orders 1-N order_items N-1 products`. Carts and orders are independent of each other (no foreign key): the cart is deleted after checkout and the order survives.
- **Money:** `DECIMAL(10,2)` unit prices and `DECIMAL(12,2)` order totals, never float. A single currency (INR); no tax or shipping.
- **Order history:** `order_items` stores `product_name` and `unit_price` as snapshots taken at purchase time, so later product edits never change past orders.
- **Guest cart:** the browser holds a random token (`secrets.token_urlsafe(32)`); the database stores only its SHA-256 hash (`carts.token_hash`), so a database leak does not expose usable cart tokens.
- **Order statuses:** the database CHECK allows `pending`, `confirmed`, `shipped`, and `cancelled`. **Checkout currently writes `confirmed` only.** There is no shipping or cancellation service.
- **Stock integrity:** `CHECK (stock_quantity >= 0)` is the last line of defence. **Checkout** runs in one transaction: row locks (`SELECT ... FOR UPDATE`, products locked in id order) and a guarded `UPDATE ... WHERE stock_quantity >= :qty`. Tests cover concurrent buyers so stock cannot go negative from oversell.
- **Foreign keys:** products referenced by carts or orders cannot be deleted (`RESTRICT`; use `is_active = 0` to retire a product). Cart items and order items cascade from their parent cart or order.

## 4. Backend: run

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --port 8000
```

- Health check: <http://127.0.0.1:8000/api/health> runs `SELECT 1` against MySQL and returns `{"status":"ok","database":"ok","version":"0.1.0","environment":"development"}`. If MySQL is unreachable it returns HTTP 503 with `"status":"degraded"` (no connection details are exposed).
- Interactive API docs (`/docs`, `/redoc`, `/openapi.json`) are available when `APP_ENV` is `development` or `test`. They are **disabled** for every other value (including `production`, `staging`, and unknown envs).
- `CORS_ORIGINS` / `ALLOWED_HOSTS`: only `development` and `test` may use local defaults and omit a strict allowlist. Every other `APP_ENV` requires non-empty, non-wildcard allowlists (fail-closed). `TrustedHostMiddleware` uses `ALLOWED_HOSTS` (defaults to `localhost,127.0.0.1,testserver` when unset in development/test only). TLS should terminate at the reverse proxy; list the public hostnames clients send in `Host`.
- CORS allows methods `GET`, `POST`, `PATCH`, `DELETE` and request header **`X-Cart-Token`** (also exposed on cart-create responses). There is no `PUT` route.

### Catalog API

Read-only catalog endpoints live under `/api/v1`. Only **active** categories and products are returned. Product prices are JSON strings (Decimal), never floats.

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/v1/categories` | Active categories, ordered by name |
| `GET` | `/api/v1/products` | Active products (newest first), with filters and pagination |
| `GET` | `/api/v1/products/{slug}` | One active product by slug (404 if missing or inactive) |

**`GET /api/v1/products` query parameters:**

| Param | Default | Notes |
| --- | --- | --- |
| `category` | — | Filter by category **slug**. Unknown or inactive slug → empty page (`items: []`, `total: 0`) |
| `q` | — | Case-insensitive name search (substring). Blank/whitespace is ignored |
| `page` | `1` | 1-based page number (`>= 1`) |
| `page_size` | `12` | Items per page (`1`–`50`) |

Example:

```http
GET /api/v1/categories
GET /api/v1/products?category=electronics&q=phone&page=1&page_size=12
GET /api/v1/products/pixel-phone
```

Product list/detail payloads include a nested category summary (`id`, `name`, `slug`). List responses use `{ "items", "page", "page_size", "total" }`.

### Guest Cart API

Server-side guest carts under `/api/v1/cart`. The browser holds a raw token; MySQL stores only its SHA-256 hash (`carts.token_hash`).

**Authentication:** send header `X-Cart-Token: <raw token>` on cart (and checkout) requests. The raw token is returned **only** when a new cart is created (`201` body field `token`, also echoed as response header `X-Cart-Token`).

| Method | Path | Token | Description |
| --- | --- | --- | --- |
| `POST` | `/api/v1/cart` | optional | No token → create cart (`201` + token). Valid token → return existing cart (`200`). Invalid/expired → `404` |
| `GET` | `/api/v1/cart` | required | Read cart and items (read-only; does not extend expiry) |
| `POST` | `/api/v1/cart/items` | required | Add a product or increase quantity. Body: `{ "product_id", "quantity" }` (`quantity` default `1`, max `999`) |
| `PATCH` | `/api/v1/cart/items/{product_id}` | required | Set absolute quantity. Body: `{ "quantity" }` (`>= 1`) |
| `DELETE` | `/api/v1/cart/items/{product_id}` | required | Remove one line |
| `DELETE` | `/api/v1/cart` | required | Clear all items; keep the cart and token |

**Money:** `unit_price`, `line_total` and `total_amount` are computed on the server with `Decimal` (JSON strings). Clients never submit prices or totals.

**Stock:** quantity after add/set must be `<= product.stock_quantity` or the API returns `409`. Inactive/missing products return `404`. Cart checks do not reserve stock; checkout remains the hard integrity gate.

**Concurrency:** mutating requests lock the cart row with `SELECT … FOR UPDATE` (and the product row when checking stock), then commit explicitly in the cart service.

**Expiry (30 days):** a cart whose `updated_at` is older than 30 days is treated as invalid (`401` on GET/mutations, `404` on `POST /cart` with that token). Item mutations refresh `updated_at`. GET does not. Abandoned carts can be purged later with:

```sql
DELETE FROM carts
WHERE updated_at < UTC_TIMESTAMP() - INTERVAL 30 DAY;
```

(`cart_items` cascade from `carts`. Index `ix_carts_updated_at` supports this. Do not run destructive purge against an unexpected database.)

Example:

```http
POST /api/v1/cart
POST /api/v1/cart/items
X-Cart-Token: <token>
Content-Type: application/json

{"product_id": 12, "quantity": 2}

GET /api/v1/cart
X-Cart-Token: <token>
```

### Checkout and Orders API

**Simulated checkout:** no payment gateway, no card collection, no charge. All money is computed on the server with `Decimal`. Clients never submit prices or totals. A successful checkout creates the order as **`confirmed` immediately**. No email is sent.

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/api/v1/checkout` | `X-Cart-Token` required | Place order from the guest cart (`201`) |
| `GET` | `/api/v1/orders/{reference}` | none | Public confirmation payload (`200`); unknown → `404`. Omits customer/shipping PII (email, phone, name, address). Checkout `201` still returns the full order including PII. |

**Checkout body:** customer name/email (required), optional phone, and shipping address fields. No `price` / `total` fields.

**Behaviour:**

1. Lock the cart (`SELECT … FOR UPDATE`), then lock cart products in **ascending product id** order.
2. Re-check active product + active category and stock under those locks.
3. Create order with status **`confirmed`** and a random public `reference` from `secrets` (e.g. `EC-A1B2C3D4E5`). Sequential database IDs are not used as public order numbers and are omitted from API responses.
4. Snapshot `product_name` and `unit_price` into `order_items`.
5. Deduct stock with guarded `UPDATE … WHERE stock_quantity >= :qty`.
6. **Delete the cart row** (items cascade) only after the above succeed.
7. **One commit** at the end; any failure rolls the entire transaction back.

**Duplicate / timeout note:** locking the cart serialises double-submit. After success the cart is gone, so a retry with the same token returns `401`. If the client times out after the server already committed, the order still exists — look it up by the `reference` from the first successful response (there is no Idempotency-Key store in this assignment).

**Errors:** `401` missing/invalid token; `409` empty cart, unavailable product, or insufficient stock; `422` validation; `404` unknown order reference; `429` rate limit on cart create, checkout, or order lookup (`{"detail":"Rate limit exceeded. Try again shortly."}` + `Retry-After`).

**Rate limits (per client IP, rolling 60s, defaults):** order lookup 30/min, cart create (`POST /cart`) 20/min, checkout 10/min. Catalogue and health are not rate-limited. Client IP is `request.client.host` unless the peer is listed in `TRUSTED_PROXY_IPS`, in which case a proxy-**overwritten** `X-Real-IP` is used. `X-Forwarded-For` is ignored. Untrusted peers cannot spoof identity via `X-Real-IP`.

Example:

```http
POST /api/v1/checkout
X-Cart-Token: <token>
Content-Type: application/json

{
  "customer_name": "Asha Rao",
  "customer_email": "asha@example.com",
  "shipping_address_line1": "12 MG Road",
  "shipping_city": "Bengaluru",
  "shipping_postal_code": "560001",
  "shipping_country": "India"
}

GET /api/v1/orders/EC-A1B2C3D4E5
```

Connection pooling (SQLAlchemy QueuePool) is configurable in `.env`: `DATABASE_POOL_SIZE` (5), `DATABASE_MAX_OVERFLOW` (10), `DATABASE_POOL_TIMEOUT` (30 s) and `DATABASE_POOL_RECYCLE` (1800 s). Connections are health-checked before use (`pool_pre_ping`) so a restarted MySQL service or dropped idle connection is replaced transparently. Session connections set `time_zone = '+00:00'` so `created_at` / `updated_at` are stored as naive UTC.

## 5. Backend: test and lint

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m pytest                  # add --cov=app for coverage
python -m ruff check .
```

Tests run against `easycart_test_db` (`TEST_DATABASE_URL`). Migrations are applied once per test session and each test runs in a transaction that is rolled back. As a safety guard, the suite refuses to run if the test database is the same as the development database or its name does not contain "test".

## 6. Frontend: setup and run

```powershell
cd frontend
npm install
npm start               # http://localhost:4200
```

The dev server proxies `/api/*` to the backend (default `http://127.0.0.1:8000`). To change the target, copy `frontend\.env.example` to `frontend\.env` and edit `API_PROXY_TARGET`.

**Customer journey** (guest only; no login):

Home (`/`) → Catalogue (`/products`) → Product detail (`/products/:slug`) → Add to cart → Cart (`/cart`) → Checkout (`/checkout`) → Order confirmation (`/orders/:reference`). Refreshing the confirmation URL reloads the public order. Checkout does not collect cards and does not send email; the UI asks the shopper to save the order reference.

The browser calls relative `/api/...` paths. In local development, `frontend/proxy.conf.js` forwards those paths to FastAPI. A production build has no API host setting, so the public site and the API must share one origin.

The home page shows categories and latest arrivals when the catalog API is up, and an error banner if the API is down.

**If your Node.js is older than 24.15**, the Angular CLI will refuse to run. Preferably upgrade Node. As a workaround you can run frontend commands through a newer Node without installing it, for example:

```powershell
npx -p node@24 npm start
npx -p node@24 npm test -- --no-watch
```

### Frontend test and build

```powershell
cd frontend
npm test -- --no-watch
npm run build           # writes frontend\dist\frontend\browser (git-ignored)
```

`npm test` runs the Angular unit tests (Vitest). `npm run build` is the production build. Its default configuration is `production` in `frontend/angular.json`.

### Playwright end-to-end tests

From `frontend`, with MySQL running and `backend\.env` defining `TEST_DATABASE_URL` for database `easycart_test_db` (a different database from `DATABASE_URL`):

```powershell
cd frontend
npm run e2e             # playwright test
npm run e2e:headed      # same suite with a visible browser
npm run e2e:report      # open the last HTML report
```

`frontend/playwright.config.ts` starts two local servers and does not reuse servers that are already running:

- FastAPI through `backend/scripts/run_e2e_api.py` on `127.0.0.1:8001`
- `ng serve` on `127.0.0.1:4201`, with `API_PROXY_TARGET` pointed at that API

The API starter and `backend/scripts/e2e_db.py` both refuse to run unless `TEST_DATABASE_URL` names exactly `easycart_test_db` and that name is not the database named by `DATABASE_URL`. Global setup migrates and seeds only that test database. The seed deletes carts, orders, products, and categories in `easycart_test_db` before inserting the E2E catalogue.

The suite has 17 tests in `frontend/e2e/` (`catalogue.spec.ts`, `cart.spec.ts`, `checkout.spec.ts`, `errors.spec.ts`, and `journey.recording.spec.ts`). One worker runs them in Google Chrome. The latest local HTML report, written to `frontend/playwright-report/`, showed **17 passed, 0 failed, 0 skipped**. That number is the result of that run of this suite. It does not mean every possible shopping case has been covered. The HTML report and videos under `frontend/test-results/` are gitignored.

On this machine the config expects `backend\.venv\Scripts\python.exe` and system Google Chrome. A bundled Playwright Chromium download is not the configured browser.

## 7. Running both together

Make sure the MySQL service is running, then use two PowerShell windows: start the backend first (step 4), then the frontend (step 6). After `alembic upgrade head`, optionally run `python scripts\seed_dev_db.py` so the catalogue is not empty. Each app also runs on its own: the frontend shows an API error if the backend is down, and the backend never depends on the frontend.

## 8. Railway deployment (not yet verified)

The repository contains a Docker setup for one Railway web service. No deployment has been completed, and this image has not been proven on Railway.

`Dockerfile` builds the Angular app with Node 24.15.0 (`npm run build`) and a Python 3.12 runtime. The runtime installs `backend/requirements.txt`, copies the FastAPI app and Alembic migrations, and includes Caddy. `Caddyfile` listens on Railway's `PORT`. It serves `dist/frontend/browser` and falls back to `index.html` for client routes. It forwards `/api/*` to Uvicorn on `127.0.0.1:8000`. `start.sh` checks the variables below, runs `python -m alembic upgrade head` from `/app/backend`, then starts Uvicorn without `--reload` and Caddy. It does not seed products.

Set these service variables. Do not use wildcards. `start.sh` exits if `APP_ENV` is `development` or `test`, if `DATABASE_URL` does not start with `mysql+pymysql://`, or if either allowlist contains `*`.

| Variable | Production value |
| --- | --- |
| `APP_ENV` | `production` |
| `DATABASE_URL` | `mysql+pymysql://USER:PASSWORD@HOST:PORT/DATABASE?charset=utf8mb4` |
| `CORS_ORIGINS` | `https://` plus the public hostname |
| `ALLOWED_HOSTS` | That hostname, with no scheme |
| `PORT` | Supplied by Railway |

Railway's generated MySQL URL usually starts with `mysql://`. The application rejects that prefix. URL-encode special characters in the password. Do not commit the URL.

Migrations do not insert products. `scripts/seed_dev_db.py` is not a production loader. `scripts/seed_production_catalogue.py` is the production catalogue loader: it inserts only missing categories and products, and it has been run successfully against the Railway production database. From `/app/backend` in the service, the command is `python scripts/seed_production_catalogue.py --confirm-production`. Health check path: `/api/health`.

`.dockerignore` keeps `.env` files, virtual environments, `node_modules`, local `dist`, and Playwright output out of the build context. `backend/.env` matches `**/.env`.

## Git

The repository is on the `main` branch. `.gitignore` excludes `.env` files (but keeps `*.example`), virtual environments, `node_modules`, caches and build output. Never commit real database credentials.

## Troubleshooting

- **`ng` says your Node.js version is too old:** upgrade Node to 24.15 or newer, or use the `npx -p node@24` workaround above.
- **`python` opens the Microsoft Store:** use `py`, or disable the "python.exe" App execution alias in Settings > Apps > Advanced app settings > App execution aliases.
- **SQLAlchemy `ImportError ... Application Control policy`:** see the SQLAlchemy Windows workaround above.
- **`alembic.exe` / `uvicorn.exe` / `pytest.exe` "An Application Control policy has blocked this file":** the same Windows policy also blocks the launcher executables pip creates in `.venv\Scripts`. Run the tools as modules instead: `python -m alembic ...`, `python -m uvicorn ...`, `python -m pytest`, `python -m ruff ...` (this README already does).
- **`Field required` for `database_url` on start-up or when running tests:** `backend\.env` is missing or does not define `DATABASE_URL`.
- **`Access denied for user ...`:** wrong user or password in `.env`, or the user lacks privileges on the database. URL-encode special characters in the password.
- **`Unknown database 'easycart_db'`:** create the databases (step 1).
- **`Can't connect to MySQL server on '127.0.0.1'`:** start the service: `Start-Service MySQL84` (name may differ; check `Get-Service MySQL*`) from an elevated PowerShell.
- **`Refusing to run tests ...`:** `TEST_DATABASE_URL` must point to `easycart_test_db`, not the development database.
- **`429 Rate limit exceeded`:** cart create, checkout, and public order lookup are limited per client IP. Wait for `Retry-After`, or raise the `RATE_LIMIT_*` values in local `.env` for development only.
- **First `ng serve` crashes with a Rust "memory allocation failed" message:** it was seen once on the first start; starting it again worked. Avoid running Angular unit tests, production build, and Playwright at the same time on a low-memory machine.
- **Port already in use:** change the port (`uvicorn ... --port 8001` and set `API_PROXY_TARGET` in `frontend\.env`).

## Decisions

- Python, FastAPI, SQLAlchemy and pytest are used even though the assignment's restriction list names Python (the requirements also ask for pytest). Confirm with the assignment owner if needed.
- The database was moved from SQLite to MySQL 8.4 in Phase 1. The SQLite file held no data and there were no migrations, so nothing was migrated.
- `cryptography` is installed alongside PyMySQL because MySQL 8's default `caching_sha2_password` authentication needs it.
- AngularJS (1.x), React, Laravel and Livewire are not used.
- Checkout is simulated: no payment provider. Public `GET /api/v1/orders/{reference}` omits customer and shipping PII.
- The frontend mirrors the backend schemas in `frontend/src/app/core/api`.
