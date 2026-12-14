# EasyCart frontend

Angular storefront for EasyCart. Pages live in `src/app/features/`. Routes are registered in `src/app/app.routes.ts`:

| Path | Page |
| --- | --- |
| `/` | Home |
| `/products` | Catalogue |
| `/products/:slug` | Product detail |
| `/cart` | Cart |
| `/checkout` | Checkout |
| `/orders/:reference` | Order confirmation |

HTTP calls use relative `/api/...` paths (`src/app/core/api/`). There is no production API host setting.

## Local development

Requires Node.js 24.15 or newer. From this directory:

```powershell
npm install
npm start
```

`npm start` runs `ng serve` at <http://localhost:4200>. `proxy.conf.js` forwards `/api` to `API_PROXY_TARGET`, or to `http://127.0.0.1:8000` when that variable is unset. Copy `.env.example` to `.env` only to change the proxy target. `.env` is gitignored.

If the installed Node is older than 24.15:

```powershell
npx -p node@24 npm start
```

## Unit tests and production build

```powershell
npm test -- --no-watch
npm run build
```

`npm test` runs the Vitest unit tests. `npm run build` runs `ng build`. The default configuration in `angular.json` is production. Output is `dist/frontend/browser` (gitignored).

## Browser end-to-end tests

```powershell
npm run e2e
npm run e2e:headed
npm run e2e:report
```

These scripts run Playwright (`playwright test`), the same suite in a visible browser, and the HTML report. The suite, ports, and database safeguards are documented in the repository root `README.md`. Do not point the tests at the development database.
