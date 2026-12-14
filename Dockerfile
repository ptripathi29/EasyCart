# Build context: repository root.
# The image serves the Angular production build and FastAPI on one port.
# .env, virtualenvs, tests, and Playwright output are not copied in.

FROM node:24.15.0-bookworm-slim AS frontend

WORKDIR /src/frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/angular.json frontend/tsconfig.json frontend/tsconfig.app.json frontend/tsconfig.spec.json ./
COPY frontend/src ./src
COPY frontend/public ./public

# package.json "build" is `ng build`; angular.json defaultConfiguration is production.
# Output path is the application-builder default: dist/frontend/browser.
RUN npm run build

FROM caddy:2-alpine AS caddy

FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    XDG_DATA_HOME=/tmp/caddy-data \
    XDG_CONFIG_HOME=/tmp/caddy-config

COPY --from=caddy /usr/bin/caddy /usr/bin/caddy

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend/alembic.ini /app/backend/alembic.ini
COPY backend/app /app/backend/app
COPY backend/migrations /app/backend/migrations
# Catalogue seeders only. E2E scripts that wipe rows are not copied.
COPY backend/scripts/seed_dev_db.py backend/scripts/seed_production_catalogue.py /app/backend/scripts/
COPY Caddyfile /etc/caddy/Caddyfile
COPY start.sh /app/start.sh
COPY --from=frontend /src/frontend/dist/frontend/browser /srv/www

RUN chmod +x /app/start.sh \
    && mkdir -p /tmp/caddy-data /tmp/caddy-config

WORKDIR /app/backend

CMD ["/app/start.sh"]
