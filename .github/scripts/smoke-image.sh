#!/usr/bin/env bash
set -euo pipefail

# Explicit synthetic integration settings keep external providers out of this check.
docker run -d --name smoke -p 127.0.0.1:18080:80 \
  -e HOST=0.0.0.0 -e PORT=80 -e TZ=UTC -e LOG_FILE=/tmp/smoke.log \
  -e DB_FILE=/tmp/smoke.sqlite -e DB_INIT_SCRIPT=/server/database/init.sql \
  -e AUTH_SESSION_TOKEN_TTL_SECONDS=300 -e AUTH_GOOGLE_CLIENT_ID=ci.invalid \
  -e RESERVATION_MAX_ACTIVE=4 -e RESERVATION_MIN_DURATION_MINUTES=20 \
  -e RESERVATION_MAX_DURATION_MINUTES=240 -e RESERVATION_FUTURE_CUTOFF_DAYS=7 \
  -e RESERVATION_SAFETY_GAP_MINUTES=5 -e EMAIL_API_KEY=synthetic \
  -e EMAIL_API_BASE_URL=invalid.example -e EMAIL_DOMAIN=invalid.example \
  -e EMAIL_SENDER_NAME=CI -e EMAIL_SENDER_EMAIL=ci@invalid.example \
  -e EMAIL_DATETIME_FORMAT=%Y-%m-%d \
  -e ACCESS_APP_NAME=CI -e ACCESS_APP_URL=invalid.example \
  -e PASSWORD_ALPHABET=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -e PASSWORD_LENGTH=12 \
  -e SCHEDULER_INTERVAL_SECONDS=60 -e WSCC_PROTOCOL_VERSION=1 \
  -e WSCC_LIVENESS_TIMEOUT=200 -e WSCC_ACK_TIMEOUT=5 remote-mac:tested
trap 'docker logs smoke; docker rm -f smoke >/dev/null' EXIT
curl --retry 15 --retry-all-errors --retry-delay 1 --fail --silent --show-error \
  http://127.0.0.1:18080/login -o "$RUNNER_TEMP/login.html"
grep -qi '<html' "$RUNNER_TEMP/login.html"
docker exec smoke test -s /server/static/public/app.css
docker exec smoke test -x /opt/remote-mac/download/remote-mac-daemon-darwin-amd64
docker exec smoke test -x /opt/remote-mac/download/remote-mac-daemon-darwin-arm64
docker exec smoke /server/.venv/bin/python -c "import sqlite3; db=sqlite3.connect('/tmp/smoke.sqlite'); assert db.execute(\"select count(*) from sqlite_master where type='table'\").fetchone()[0] > 0"
