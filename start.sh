#!/usr/bin/env bash
# Railway entrypoint. Migrates, then runs Uvicorn and Caddy.
# Never prints connection URLs, passwords, or tokens.
set -euo pipefail

require_var() {
  local name="$1"
  if [[ -z "${!name:-}" ]]; then
    echo "Missing required environment variable: ${name}" >&2
    exit 1
  fi
}

reject_wildcard() {
  local name="$1"
  local value="${!name}"
  if [[ "${value}" == *'*'* ]]; then
    echo "${name} must not contain a wildcard (value not shown)." >&2
    exit 1
  fi
}

require_var PORT
require_var APP_ENV
require_var DATABASE_URL
require_var CORS_ORIGINS
require_var ALLOWED_HOSTS

case "${APP_ENV}" in
  development|test)
    echo "Refusing to start: APP_ENV must not be development or test." >&2
    exit 1
    ;;
esac

case "${DATABASE_URL}" in
  mysql+pymysql://*) ;;
  *)
    echo "DATABASE_URL must start with mysql+pymysql:// (value not shown)." >&2
    exit 1
    ;;
esac

reject_wildcard CORS_ORIGINS
reject_wildcard ALLOWED_HOSTS

cd /app/backend

echo "Applying database migrations."
python -m alembic upgrade head

echo "Starting API on 127.0.0.1:8000."
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 &
api_pid=$!

stop_children() {
  kill "${api_pid}" "${proxy_pid:-}" 2>/dev/null || true
}
trap stop_children INT TERM

ready=0
for _ in $(seq 1 30); do
  if ! kill -0 "${api_pid}" 2>/dev/null; then
    echo "API process exited during startup." >&2
    wait "${api_pid}" || true
    exit 1
  fi
  if python -c 'import socket; s=socket.create_connection(("127.0.0.1", 8000), 1); s.close()'; then
    ready=1
    break
  fi
  sleep 1
done
if [[ "${ready}" -ne 1 ]]; then
  echo "API did not accept connections on 127.0.0.1:8000." >&2
  stop_children
  exit 1
fi

echo "Starting Caddy on the assigned port."
caddy run --config /etc/caddy/Caddyfile --adapter caddyfile &
proxy_pid=$!

wait -n "${api_pid}" "${proxy_pid}"
status=$?
echo "A process exited (status ${status}). Stopping the service." >&2
stop_children
wait || true
exit "${status}"
