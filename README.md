# EasyCart

A small e-commerce application built for a technical assignment.

- **Frontend:** Angular (latest stable, standalone components and signals), in `frontend/`
- **Backend:** Python FastAPI + SQLAlchemy 2.x + SQLite, in `backend/`
- **Tests:** pytest (backend), Angular unit tests with Vitest (frontend), Playwright E2E (planned)

> Status: **Phase 1 (project foundation)**. The repo contains the project skeleton, a health-check API and test setup only. No shopping features are implemented yet.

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
    .env.example               APP_ENV, DATABASE_URL, CORS_ORIGINS, DATABASE_ECHO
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
      db/                      engine, session, declarative base
      core/                    settings loaded from environment
    tests/                     pytest suite
```

Layering on the backend: `api (routes)` -> `services` -> `repositories` -> `db`. Routes never touch the database, and services never import FastAPI.

## Prerequisites (Windows)

| Tool | Version | Check |
| --- | --- | --- |
| Node.js | 24.15 or newer (or 22.22.3+ / 26+) | `node -v` |
| npm | bundled with Node | `npm -v` |
| Python | 3.11 or newer (developed on 3.14) | `py --version` |
| Git | any recent version | `git --version` |

Use **PowerShell**. On Windows, use `py` rather than `python` (see Troubleshooting).

## 1. Backend: first-time setup

```powershell
cd backend

# Create and activate a virtual environment
py -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies (includes the SQLAlchemy Windows workaround, see below)
$env:DISABLE_SQLALCHEMY_CEXT = "1"
pip install --no-binary SQLAlchemy -r requirements-dev.txt

# Create your local environment file (git-ignored)
copy .env.example .env
```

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

## 2. Backend: run

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

- Health check: <http://127.0.0.1:8000/api/health> returns `{"status":"ok","database":"ok","version":"0.1.0","environment":"development"}` (HTTP 503 with `"status":"degraded"` if the database is unreachable).
- Interactive API docs: <http://127.0.0.1:8000/docs>
- The SQLite file `backend/easycart.db` is created on first start and is git-ignored.

Configuration comes from environment variables or `backend/.env` (see `backend/.env.example`). No secrets are committed.

## 3. Backend: test and lint

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pytest                  # add --cov=app for coverage
ruff check .
```

Tests use an isolated in-memory SQLite database and never touch `easycart.db`.

## 4. Frontend: setup and run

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

## 5. Running both together

Use two PowerShell windows. Start the backend first (step 2), then the frontend (step 4). Each also runs on its own: the frontend shows "Backend: offline" if the API is down, and the backend never depends on the frontend.

## Git

The repository is initialized on the `main` branch. `.gitignore` excludes `.env` files (but keeps `*.example`), virtual environments, `node_modules`, SQLite/database files, caches and build output.

## Troubleshooting

- **`ng` says your Node.js version is too old:** upgrade Node to 24.15 or newer, or use the `npx -p node@24` workaround above.
- **`python` opens the Microsoft Store:** use `py`, or disable the "python.exe" App execution alias in Settings > Apps > Advanced app settings > App execution aliases.
- **SQLAlchemy `ImportError ... Application Control policy`:** see the SQLAlchemy Windows workaround above.
- **First `ng serve` crashes with a Rust "memory allocation failed" message:** it was seen once on the first start; starting it again worked.
- **Port already in use:** change the port (`uvicorn ... --port 8001` and set `API_PROXY_TARGET` in `frontend\.env`).

## Decisions

- Python, FastAPI, SQLAlchemy and pytest are used even though the assignment's restriction list names Python (the requirements also ask for pytest). Confirm with the assignment owner if needed.
- AngularJS (1.x), React, Laravel and Livewire are not used.
- The frontend mirrors the backend schemas in `frontend/src/app/core/api`.
