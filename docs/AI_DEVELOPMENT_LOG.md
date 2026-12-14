# AI development log

EasyCart was built with a human developer directing an AI coding assistant inside the editor. This note describes how that assistance was used. It does not quote historical prompts word for word, and it does not treat AI output as correct until a person or a recorded test run checked it.

## How the assistant was used

The usual workflow was: inspect the existing files, do only the requested change, and stop. The developer asked for read-only checks before implementation, and for narrow edits after those checks.

Representative workflows from this project:

- **Planning and inspection.** Ask for a read-only pass over the repository: routes, API URL handling, migrations, environment variables, and whether a production build or a deploy file already exists. The assistant reported what it could see in the tree and named gaps instead of inventing hosting accounts or credentials.
- **Implementation assistance.** After an inspection, ask for a small set of new files or test edits, with explicit files that must not change. Examples include the Railway `Dockerfile`, `Caddyfile`, and `start.sh`, and later `.dockerignore`. The assistant was told to follow paths already present in `angular.json`, `package.json`, and Alembic, not to guess an output directory.
- **Debugging.** When a production-style build or a browser suite failed, ask for the terminal or the Playwright report first, without starting a second run. The assistant read the saved report totals and the assertion text.
- **Test troubleshooting.** A failing "Add to cart" locator was compared with `product-detail.page.html`. The page intentionally shows one main button and recommendation buttons. The fix stayed in `frontend/e2e/` and did not remove the recommendation buttons. A later cart failure was compared with `cart.page.html`: two links share the product name, and **Clear cart** opens a confirmation instead of emptying the cart immediately. The test was updated to match that behavior. The developer then re-ran the suite.

## What the human verified

The assistant did not deploy the app, and it did not treat a written test as proof that the test passed.

- A local production build was run when the developer asked for that verification. The assistant reported the exit code and the style-budget warnings.
- Playwright was run by the developer in the editor terminal. The assistant only read the finished HTML report. The latest report it inspected showed 17 passed, 0 failed, and 0 skipped. That is a result for that run, not a claim that the assistant had executed the suite itself or that every shopping case is covered.
- Database URLs were read only to report database names. Passwords and full URLs were not written into docs or chat summaries.
- Git history, the GitHub remote, and a push of `main` happened only when the developer asked. Uncommitted E2E files were left unstaged until a later explicit request.

## What was not left to the assistant

AI suggestions were sometimes wrong until the code was re-read. The first E2E failures were real selector and expectation mistakes, not a reason to change the storefront. Deployment files were written from the current tree and then reviewed again in a read-only pass. No automated step marked that review as a successful Railway deploy.

The assistant was also instructed not to print secrets, not to seed a production database, and not to run the development seeder as if it were safe for Railway.
