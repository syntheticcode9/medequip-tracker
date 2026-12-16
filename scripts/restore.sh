#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
test -s "${1:?Supply dump path relative to project root}"
test "${CONFIRM_RESTORE:-}" = tracker || { echo "Set CONFIRM_RESTORE=tracker to replace tracker records"; exit 1; }
docker compose exec -T db pg_restore -l <"$1" >/dev/null
docker compose stop proxy scheduler web
docker compose exec -T db pg_restore -U tracker -d tracker --no-owner --no-privileges --single-transaction --clean --if-exists <"$1"
docker compose run --rm --no-deps web python manage.py migrate --noinput
docker compose run --rm --no-deps web python manage.py shell -c 'from django.contrib.sessions.models import Session; Session.objects.all().delete()'
docker compose up -d --wait
