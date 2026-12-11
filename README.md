# EasyCart

A small e-commerce application built for a technical assignment.

- **Frontend:** Angular (latest stable, standalone components and signals), in `frontend/`
- **Backend:** Python FastAPI + SQLAlchemy 2.x + PyMySQL, with Alembic migrations, in `backend/`
- **Database:** MySQL 8.4 (`easycart_db` for development, `easycart_test_db` for automated tests)
- **Tests:** pytest (backend), Angular unit tests with Vitest (frontend), Playwright E2E (planned)

> Status: **Phase 1 (project foundation)**. The repo contains the project skeleton, a health-check API, migrations and test setup only. No shopping features are implemented yet.

> Technology note: the assignment's restriction list names Python, while its requirements also call for pytest. Python/FastAPI is used on the project owner's decision. See "Decisions" below.

## Repository layout

```
EasyCart/
  README.md
  .gitignore
  frontend/                    Angular app (http://localhost:4200)
    proxy.conf.js              dev proxy: /api -> backend
    .env.example               API_PROXY_TARGET
    src/app/
      core/api/                HTTP data access (HealthService)
      features/home/           routed page (placeholder home)
  backend/                     FastAPI app (http://127.0.0.1:8000)
    .env.example               DATABASE_URL, TEST_DATABASE_URL, pool settings, CORS
    alembic.ini                Alembic config (no database URL stored here)
    migrations/                Alembic environment and versions/
    pyproject.toml             pytest and ruff configuration
    requirements.txt           runtime dependencies (pinned)
    requirements-dev.txt       test and lint dependencies (pinned)
    app/
      main.py                  app factory, CORS, lifespan
      api/                     routes (HTTP only) and dependency wiring
      schemas/                 Pydantic request/response models
      services/                business logic
      repositories/            database access (queries)
      models/                  SQLAlchemy ORM models (none yet)
      db/                      engine + pooling, sessions, declarative base
      core/                    settings loaded from environment
    tests/                     pytest suite (runs against easycart_test_db)
```

Layering on the backend: `api (routes)` -> `services` -> `repositories` -> `db`. Routes never touch the database, and services never import FastAPI. Configuration (`core/config.py`), engine and sessions (`db/session.py`) and models (`models/`) are kept in separate modules.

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
# Later, when models exist:
python -m alembic revision --autogenerate -m "describe the change"
```

Always run Alembic from inside `backend\` (its config resolves the `app` package relative to the current folder). `python -m alembic ...` is used instead of the `alembic` command because Windows Application Control can block the generated `.exe` launchers in `.venv\Scripts` (see Troubleshooting).

The database URL comes from `DATABASE_URL` in `backend\.env`; it is not stored in `alembic.ini`. The tests apply migrations to `easycart_test_db` automatically.

## 4. Backend: run

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --port 8000
```

- Health check: <http://127.0.0.1:8000/api/health> runs `SELECT 1` against MySQL and returns `{"status":"ok","database":"ok","version":"0.1.0","environment":"development"}`. If MySQL is unreachable it returns HTTP 503 with `"status":"degraded"` (no connection details are exposed).
- Interactive API docs: <http://127.0.0.1:8000/docs>

Connection pooling (SQLAlchemy QueuePool) is configurable in `.env`: `DATABASE_POOL_SIZE` (5), `DATABASE_MAX_OVERFLOW` (10), `DATABASE_POOL_TIMEOUT` (30 s) and `DATABASE_POOL_RECYCLE` (1800 s). Connections are health-checked before use (`pool_pre_ping`) so a restarted MySQL service or dropped idle connection is replaced transparently.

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

The home page shows "Backend: online" when the API is reachable and "Backend: offline" otherwise.

**If your Node.js is older than 24.15**, the Angular CLI will refuse to run. Preferably upgrade Node. As a workaround you can run any frontend command through a newer Node without installing it, for example:

```powershell
npx -p node@24 npm start
npx -p node@24 npm test -- --no-watch
```

### Frontend test and build

```powershell
cd frontend
npm test -- --no-watch
npm run build           # output in frontend\dist (git-ignored)
```

## 7. Running both together

Make sure the MySQL service is running, then use two PowerShell windows: start the backend first (step 4), then the frontend (step 6). Each also runs on its own: the frontend shows "Backend: offline" if the API is down, and the backend never depends on the frontend.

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
- **First `ng serve` crashes with a Rust "memory allocation failed" message:** it was seen once on the first start; starting it again worked.
- **Port already in use:** change the port (`uvicorn ... --port 8001` and set `API_PROXY_TARGET` in `frontend\.env`).

## Decisions

- Python, FastAPI, SQLAlchemy and pytest are used even though the assignment's restriction list names Python (the requirements also ask for pytest). Confirm with the assignment owner if needed.
- The database was moved from SQLite to MySQL 8.4 in Phase 1. The SQLite file held no data and there were no migrations, so nothing was migrated. SQLite-specific code and ignore rules were removed.
- `cryptography` is installed alongside PyMySQL because MySQL 8's default `caching_sha2_password` authentication needs it.
- AngularJS (1.x), React, Laravel and Livewire are not used.
- The frontend mirrors the backend schemas in `frontend/src/app/core/api`.
