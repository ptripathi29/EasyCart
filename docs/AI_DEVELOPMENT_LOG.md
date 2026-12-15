# AI development log

EasyCart was built with a human developer directing an AI coding assistant inside the editor. This note describes how that assistance was used. It does not quote historical prompts word for word, and it does not treat AI output as correct until a person or a recorded test run checked it. The assistant did not write the application on its own.

The usual workflow was: inspect the existing files, do only the requested change, and stop. The developer asked for read-only checks before implementation, and for narrow edits after those checks.

## Planning

The developer chose the stack. Python, FastAPI, and pytest are used even though the assignment restriction list names Python. The database is MySQL. Checkout is simulated and does not use a payment gateway.

The assistant was then asked for read-only inspections of the repository: project structure, routes, API URL handling, migrations, environment variables, and whether a production build or deploy file already existed. It reported what was in the tree and named gaps. It did not invent hosting accounts or credentials.

## Implementation

Under that direction, the assistant helped develop and refine the storefront: homepage, catalogue, product details, cart, checkout, and order confirmation. A visual review used the GrooveShop reference storefront. Deployment files were a later, separate request. The assistant added `Dockerfile`, `Caddyfile`, and `start.sh`, and later `.dockerignore`, using paths already present in `angular.json`, `package.json`, and Alembic rather than guessing an output directory. Those files were reviewed again in a read-only pass. That review was not a Railway deployment.

The production catalogue seeder, `backend/scripts/seed_production_catalogue.py`, was added only after the development seeder was confirmed unsafe for Railway. It requires `--confirm-production` and `APP_ENV=production`, checks the connected database name, and inserts missing categories and products only. It does not delete or overwrite existing rows. `start.sh` does not run it.

## Human oversight

AI suggestions were sometimes wrong until the code was re-read. The first Playwright failures were selector and expectation mistakes, not a reason to change the storefront. A failing "Add to cart" locator was compared with `product-detail.page.html`. The page intentionally shows one main button and recommendation buttons. The fix stayed in `frontend/e2e/` and did not remove the recommendation buttons. A later cart failure was compared with `cart.page.html`: two links share the product name, and **Clear cart** opens a confirmation instead of emptying the cart immediately. The test was updated to match that behavior. The developer then re-ran the suite.

The production seeder was reviewed read-only before it was committed. The review checked that it only inserts missing rows and that the image copies the seeder into the runtime image.

A later request to reset the test database exposed a different guard. The normal Alembic command reads `DATABASE_URL` from `migrations/env.py`, which points at `easycart_db` on this machine. That command was not run. The developer then asked for the connection-injection path already used by the tests: `config.attributes["connection"]`. Before the downgrade, `TEST_DATABASE_URL` was checked for host `127.0.0.1` and database `easycart_test_db`. `easycart_db` and any other host were rejected. The live `SELECT DATABASE()` result was checked again on that connection, and only then was `downgrade` to `base` run. The E2E seeder was not run as part of that reset.

Git history, the GitHub remote, and a push of `main` happened only when the developer asked. Uncommitted E2E files were left unstaged until a later explicit request. Database URLs were read only to report database names. Passwords and full URLs were not written into docs or chat summaries.

## Debugging and testing

The assistant did not treat a written test as proof that the test passed. Commands below were run in the editor only when the developer asked for that run. They were not started on a schedule or by an unattended agent.

When a production-style build was requested, it was run once and the exit code and style-budget warnings were reported. When a browser suite failed, the saved terminal output or Playwright report was read first, without starting a second run.

**Backend, first supervised run.** From `backend`:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest
```

Result: 169 passed, 8 failed, 0 skipped. Exit code 1. The failures were leftover rows in `easycart_test_db` from Playwright, including categories named `E2E Electronics` and `E2E Grocery` and an extra committed order. Pytest rolls back only the rows created inside each test transaction. It does not clear rows that Playwright already committed. A read-only inspection of the fixtures and `backend/scripts/e2e_db.py` established that. No application code was changed. The test database was then reset as described above, and the same pytest command was run once more.

**Backend, rerun after that reset.** Same command. Result: 177 passed, 0 failed, 0 skipped. Exit code 0.

**Frontend unit tests, same day as the backend rerun.** The documented command is `npm test -- --no-watch` from `frontend`. With the installed Node 24.12.0 it exited with code 3 before any test started, because the frontend requires Node 24.15 or newer. The same script was then run once under Node 24.15.0:

```powershell
npx -p node@24.15.0 npm test -- --no-watch
```

Result: 99 passed, 0 failed, 0 skipped. Exit code 0. Vitest was already limited to one worker. Playwright was not part of this command.

**Playwright, 14 December 2026.** The developer ran the browser suite in the editor terminal. The assistant did not run it. The assistant read the saved HTML report at `frontend/playwright-report/index.html`. That report records 17 passed, 0 failed, and 0 skipped. A later read-only check confirmed the same report, the journey `video.webm`, and the trace ZIP were still on disk. That 14 December result is separate from the backend and frontend runs above. It does not mean every shopping case has been covered.

## Production

The development seeder, `scripts/seed_dev_db.py`, writes only to `easycart_db` and must not be used on production or Railway. The separate guarded production seeder was run successfully by the developer. The assistant did not deploy Railway and did not seed the production database.
